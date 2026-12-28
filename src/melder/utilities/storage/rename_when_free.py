import time
from pathlib import Path


def rename_when_free(unfinished: Path, finished: Path, attempts: int, delay_seconds: float) -> None:
    """
    Rename a file onto its place, and wait a moment when the system refuses that because the place is in use.

    Purpose:
        A file that is written under another name first, and then renamed, is always whole for whoever reads it. Windows
        refuses such a rename while another handle holds the old file open without FILE_SHARE_DELETE: a reader or a
        writer in another process, an on-access scanner or an indexer. It says PermissionError ([WinError 5]), and the
        holder usually lets go within milliseconds.

    Contract:
        - Always tries once. A PermissionError is tried again, up to `attempts` in all, with `delay_seconds` times the
          number of the attempt between them.
        - Any other OSError is final at once.
        - The caller chooses the numbers. On other systems than Windows, a refusal has nothing to do with who has the
          file open, so one attempt is enough there.

    Threading:
        Sleeps in the calling thread, with whatever locks that thread holds.

    Args:
        unfinished: The file that was written.
        finished: Its place. A file that is there already is replaced.
        attempts: How often to try, at least once.
        delay_seconds: The first pause.

    Raises:
        PermissionError: The last attempt was refused, too.
        OSError: Any other failure of the rename.
    """
    attempt = 1
    while True:
        try:
            unfinished.replace(finished)
            return
        except PermissionError:
            if attempt >= attempts:
                raise
        time.sleep(delay_seconds * attempt)
        attempt += 1
