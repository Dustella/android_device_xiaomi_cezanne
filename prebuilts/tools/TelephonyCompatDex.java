package com.android.tools.smali.dexlib2.writer.pool;

import com.android.tools.smali.dexlib2.DexFileFactory;
import com.android.tools.smali.dexlib2.iface.ClassDef;
import com.android.tools.smali.dexlib2.iface.DexFile;
import com.android.tools.smali.dexlib2.iface.Method;
import com.android.tools.smali.dexlib2.immutable.ImmutableClassDef;
import com.android.tools.smali.dexlib2.Opcodes;
import com.android.tools.smali.dexlib2.writer.io.FileDataStore;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Builds the Android 11 API used by the cezanne IMS plugins and EngineerMode. */
public final class TelephonyCompatDex extends DexPool {
    private TelephonyCompatDex(Opcodes opcodes) {
        super(opcodes);
    }

    // DexWriter traverses parameter names three times. ClassPool returns a single-use
    // iterator in this release, which writes invalid debug_info_item parameter indexes.
    @Override
    protected SectionProvider getSectionProvider() {
        return new DexPoolSectionProvider() {
            @Override
            public ClassPool getClassSection() {
                return new ClassPool(TelephonyCompatDex.this) {
                    @Override
                    public Iterable<CharSequence> getParameterNames(PoolMethod method) {
                        List<CharSequence> names = new ArrayList<>();
                        super.getParameterNames(method).forEach(names::add);
                        return names;
                    }
                };
            }
        };
    }

    private static final String TELEPHONY = "Lcom/mediatek/internal/telephony/";
    private static final String WFO = "Lcom/mediatek/wfo/";

    public static void main(String[] args) throws IOException {
        DexFile stock = DexFileFactory.loadDexFile(args[0], null);
        TelephonyCompatDex output = new TelephonyCompatDex(stock.getOpcodes());
        Set<String> binder = new HashSet<>();
        for (String name : List.of("IWifiOffloadService", "IWifiOffloadListener")) {
            for (String suffix : List.of("", "$Default", "$Stub", "$Stub$Proxy")) {
                binder.add(WFO + name + suffix + ";");
            }
        }
        binder.add(WFO + "DisconnectCause;");
        binder.add(WFO + "DisconnectCause$1;");

        // Retain the original method bodies, including the invalid-slot logging path.
        Set<String> methods = new HashSet<>(List.of(
                TELEPHONY + "RadioCapabilitySwitchUtil;->getMainCapabilityPhoneId()I",
                TELEPHONY + "MtkSuppServHelper;->encryptString(Ljava/lang/String;)Ljava/lang/String;",
                TELEPHONY + "dataconnection/MtkDcHelper;->isCdma4GDualModeCard(I)Z",
                TELEPHONY + "dataconnection/MtkDcHelper;->logd(Ljava/lang/String;)V"));
        for (ClassDef cls : stock.getClasses()) {
            if (binder.remove(cls.getType())) {
                output.internClass(cls);
                continue;
            }
            List<Method> selected = new ArrayList<>();
            for (Method method : cls.getDirectMethods()) {
                if (methods.remove(method.toString())) {
                    selected.add(method);
                }
            }
            if (!selected.isEmpty()) {
                // These static APIs have no instance state or class initializer dependencies.
                output.internClass(new ImmutableClassDef(cls.getType(), cls.getAccessFlags(),
                        "Ljava/lang/Object;", List.of(), cls.getSourceFile(), Set.of(),
                        List.of(), selected));
            }
        }
        if (!binder.isEmpty() || !methods.isEmpty()) {
            throw new IllegalStateException("Missing stock telephony APIs: " + binder + methods);
        }
        output.writeTo(new FileDataStore(new File(args[1])));
    }
}
