#include <dlfcn.h>
#include <stdlib.h>

__attribute__((visibility("hidden"))) void *cezanne_lookup_agps(void) {
    // The stock ARM32 mnld executable exports this name in the global group.
    void *callback = dlsym(RTLD_DEFAULT, "mtk_gps_sys_agps_disaptcher_callback");
    if (callback == NULL) {
        abort();
    }
    return callback;
}
