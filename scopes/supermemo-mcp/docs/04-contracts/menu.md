# Observations

## Process result

For one finite `psutil.process_iter` snapshot, match the lowercased
name exactly against `sm18.exe` and `sm19.exe`, not the path, prefix or
title. A missing name, or `NoSuchProcess` or `AccessDenied` when reading
a row, contributes nothing. Return `None`, the sole original process
object, or raise `RuntimeError` for ambiguity. This says nothing about
liveness after return, PID reuse or a failed iterator.

## Display

A nonzero window of class `#32768` with a nonzero menu handle and
positive item count is a popup sample. Display the first such sample
and any changed pair. Repeated pairs suppress updates even if the
item content changed. A poll without a window leaves the display alone;
a window that fails any popup test clears a previous pair. This rule
depends on observations, not continuous tracking or identity across
handle reuse. Stop assumes a delivered interrupt and returning native
and console calls; the polling period is not a deadline.

Present items in position order starting at 1. Zero means Enabled;
list the checked, default, disabled, grayed and highlight bits in that
order when set. A failed state read (`-1`) means Unknown. Keep item text
and ID independent of that failure. Display separators and owner-drawn
entries by kind. An unavailable ID is `-1`.

## Label transfer

For a stable ordinary menu item, query by position. With no size, try a
length-only query. With a positive size, pass the address of a writable
wide-character buffer with room for a terminator. Use its content after
a successful read. Remove accelerator ampersands and mark whitespace-only
text as empty. A failed final transfer is a positional failure, not
a successful empty label. A failed first query or still missing size
takes the legacy string fallback. Separator, owner-drawn and bitmap
items have their own descriptions. Do not infer a stable item across
arbitrary changes to an actual desktop.
