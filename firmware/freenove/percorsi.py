"""Per PlatformIO: nel programma compilato restano i nomi dei file, ma non le cartelle di chi lo compila."""
Import("env")  # noqa: F821

for cartella, al_posto in (("$PROJECT_PACKAGES_DIR", "pacchetti"), ("$PROJECT_LIBDEPS_DIR", "librerie"),
                           ("$PROJECT_DIR", "alessio")):
    vera = env.subst(cartella)  # noqa: F821
    for v in {vera, vera.replace("\\", "/")}:
        env.Append(CCFLAGS=[f"-fmacro-prefix-map={v}={al_posto}"])  # noqa: F821
