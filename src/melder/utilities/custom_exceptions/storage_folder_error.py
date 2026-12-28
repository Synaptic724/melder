class StorageFolderError(OSError):
    """
    Purpose:
        Signal that a checkpoint or a formation couldn't be written into Melder's data folder (0.2.8354, GitHub #488).

    Raised When:
        The system refuses the folder, the file or its rename: a read-only disk, missing rights, or no space left.
        `Crystallizer.flush_checkpoint` and `Crystallizer.save_formation` raise it. An automatic checkpoint that can't
        be written logs it instead, because the change that set it off has nothing to do with the folder.

    What To Do About It:
        Make the folder that the message names writable. Or move everything that Melder stores: set the variable
        `MELDER_HOME` to an absolute path, or use `AetherConfiguration.with_melder_home(path)` before the first world.

    Contract:
        - An `OSError`: code that catches `OSError` around a save keeps working. The error of the system is its cause.
        - The checkpoint itself isn't lost. It stays in memory, and can be flushed again.
        - A cache that can't be written never raises this. It's skipped, because Melder can make it again.

    Registration:
        A public exception type; import, raise and catch freely. Like every Melder class it is refused as a spell
        registration.

    Subsystem Context:
        One of the `utilities/custom_exceptions/` types. It imports nothing from the runtime.

    System Context:
        Fires at the border between the Crystallizer and the disk, in `CrystallizerCache`.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Raised when a checkpoint or formation can't be written to Melder's data folder (an OSError).
        Make the named folder writable, or set MELDER_HOME / AetherConfiguration.with_melder_home(path); then flush
        again.
    """

    __slots__ = ()
