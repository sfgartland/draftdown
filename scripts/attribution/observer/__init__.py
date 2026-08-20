"""Process observation: who actually wrote a file, as seen by the kernel.

Split so that the only privileged component is also the only untestable one.
`classify` and `spool` are pure and run without root; `daemon` holds the
fanotify plumbing and makes no attribution decision, so a bug there can fail to
record something but cannot mislabel it.
"""
