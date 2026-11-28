// SPDX-License-Identifier: Apache-2.0
#include <fcntl.h>
#include <linux/magic.h>
#include <mutex>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <unistd.h>
#include <selinux/android.h>

#include <android-base/logging.h>
#include <android-base/properties.h>
#include <android-base/unique_fd.h>
#include <bootloader_message/bootloader_message.h>

namespace {
using android::base::GetProperty;
using android::base::unique_fd;
constexpr char kState[] = "cezanne-boot-failures";
std::mutex state_lock;
int prior_failures = 0;
bool eligible = false;
const char* decision = nullptr;

unique_fd OpenMetadata() {
    unique_fd dir(open("/metadata", O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    struct stat mount_stat, block;
    struct statfs fs;
    if (dir < 0 || fstat(dir, &mount_stat) || fstatfs(dir, &fs) ||
        fs.f_type != EXT4_SUPER_MAGIC || stat("/dev/block/by-name/md_udc", &block) ||
        !S_ISBLK(block.st_mode) || mount_stat.st_dev != block.st_rdev) return {};
    return dir;
}

bool EligibleFailure(const std::string& target) {
    return target == "reboot,bootloader,bootstrap-apexd-failed" ||
           target == "reboot,apexd-failed" || target == "reboot,vold-failed" ||
           target == "reboot,netbpfload-missing" || target == "reboot,netd1shot-fail";
}
}  // namespace

// Called once by PID 1 after early block devices have been relabeled.
void vendor_boot_checkpoint() {
    auto dir = OpenMetadata();
    if (dir < 0) {
        LOG(WARNING) << "cezanne rescue: metadata unavailable at checkpoint";
        return;
    }
    if (selinux_android_restorecon("/metadata", 0) < 0) return;
    unique_fd state(openat(dir, kState, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
    if (state >= 0) {
        struct stat st;
        char record[2];
        if (fstat(state, &st) || !S_ISREG(st.st_mode) || st.st_uid != 0) return;
        const auto size = TEMP_FAILURE_RETRY(read(state, record, sizeof(record)));
        if (size < 0) return;
        if (size == 1 && record[0] == '1') prior_failures = 1;
        // Consume the record before arming. Success, an intentional reboot, or an
        // unrelated failure leaves zero on disk without a late service or /data.
        if (unlinkat(dir, kState, 0) || fsync(dir)) return;
    } else if (errno != ENOENT) {
        return;
    }
    const auto mode = GetProperty("ro.boot.mode", "");
    eligible = access("/system/bin/recovery", F_OK) != 0 && (mode.empty() || mode == "normal");
    const auto reason = GetProperty("ro.boot.bootreason", "");
    if (reason != "reboot" && reason != "lk_crash") prior_failures = 0;
}

// The property service can notify completion concurrently with a service exit.
void vendor_boot_completed() {
    std::lock_guard guard(state_lock);
    eligible = false;
    prior_failures = 0;
    if (decision) {
        auto dir = OpenMetadata();
        if (dir >= 0 && unlinkat(dir, kState, 0) == 0 && fsync(dir) < 0) {
            PLOG(WARNING) << "cezanne rescue: syncing completion";
        }
        decision = nullptr;
    }
}

// Only init's reboot_on_failure service callbacks call this on the main thread.
std::string vendor_boot_failure_target(const std::string& target) {
    std::lock_guard guard(state_lock);
    if (!eligible || !EligibleFailure(target) || GetProperty("sys.boot_completed", "") == "1") {
        return target;
    }
    if (decision) return decision;
    auto dir = OpenMetadata();
    if (dir < 0) return target;
    const int count = prior_failures + 1;
    if (count == 1) {
        unique_fd state(openat(dir, kState, O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW | O_CLOEXEC, 0600));
        const char record = '0' + count;
        if (state < 0) return target;
        if (TEMP_FAILURE_RETRY(write(state, &record, 1)) != 1 || fsync(state) || fsync(dir)) {
            unlinkat(dir, kState, 0);
            fsync(dir);
            return target;
        }
        decision = "reboot";
    } else {
        // Init owns the BCB write. Do not turn stale recovery arguments into a
        // wipe or supersede an existing OTA, bootloader or recovery command.
        bootloader_message boot{};
        std::string error;
        decision = "reboot";
        if (read_bootloader_message(&boot, &error) && boot.command[0] == 0 &&
            boot.recovery[0] == 0 && boot.stage[0] == 0) {
            decision = "reboot,recovery";
        } else {
            LOG(WARNING) << "cezanne rescue: misc busy or unavailable " << error;
        }
    }
    LOG(WARNING) << "cezanne rescue: " << target << " failure " << count << "/2 -> " << decision;
    return decision;
}
