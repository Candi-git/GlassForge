/* GlassForge native bootstrap: load the managed agent into the game's Mono runtime. */
typedef void *HMODULE; typedef void *HANDLE; typedef void *FARPROC;
typedef unsigned long DWORD;
HMODULE GetModuleHandleA(const char *);
FARPROC GetProcAddress(HMODULE, const char *);

typedef void *(*FnDomainGet)(void);
typedef void *(*FnThreadAttach)(void *);
typedef void (*FnThreadDetach)(void *);
typedef void *(*FnDomainAssemblyOpen)(void *, const char *);
typedef void *(*FnAssemblyGetImage)(void *);
typedef void *(*FnClassFromName)(void *, const char *, const char *);
typedef void *(*FnClassGetMethod)(void *, const char *, int);
typedef void *(*FnRuntimeInvoke)(void *, void *, void **, void **);

__attribute__((dllexport)) int GFStart(const char *assembly_path) {
    HMODULE mono = GetModuleHandleA("mono-2.0-bdwgc.dll");
    if (!mono) return -1;
    FnDomainGet domain_get = (FnDomainGet)GetProcAddress(mono, "mono_get_root_domain");
    FnThreadAttach thread_attach = (FnThreadAttach)GetProcAddress(mono, "mono_thread_attach");
    FnThreadDetach thread_detach = (FnThreadDetach)GetProcAddress(mono, "mono_thread_detach");
    FnDomainAssemblyOpen assembly_open = (FnDomainAssemblyOpen)GetProcAddress(mono, "mono_domain_assembly_open");
    FnAssemblyGetImage assembly_image = (FnAssemblyGetImage)GetProcAddress(mono, "mono_assembly_get_image");
    FnClassFromName class_from_name = (FnClassFromName)GetProcAddress(mono, "mono_class_from_name");
    FnClassGetMethod method_from_name = (FnClassGetMethod)GetProcAddress(mono, "mono_class_get_method_from_name");
    FnRuntimeInvoke runtime_invoke = (FnRuntimeInvoke)GetProcAddress(mono, "mono_runtime_invoke");
    if (!domain_get || !thread_attach || !thread_detach || !assembly_open || !assembly_image || !class_from_name || !method_from_name || !runtime_invoke) return -2;
    void *domain = domain_get();
    if (!domain) return -3;
    void *thread = thread_attach(domain);
    void *assembly = assembly_open(domain, assembly_path);
    if (!assembly) return -4;
    void *image = assembly_image(assembly);
    if (!image) return -5;
    void *klass = class_from_name(image, "GlassForge", "Agent");
    if (!klass) return -6;
    void *method = method_from_name(klass, "Start", 0);
    if (!method) return -7;
    void *exc = 0;
    runtime_invoke(method, 0, 0, &exc);
    if (thread) thread_detach(thread);
    if (exc) return -8;
    return 0;
}
