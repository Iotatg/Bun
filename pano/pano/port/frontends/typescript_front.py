"""TypeScript becomes the IR: the annotations are dropped, then it is JavaScript.

A type annotation says what a value is expected to be; it does not change
what the program computes, and the core has no types to put it in.  So the
front end removes `: T`, `interface`, `type` and `as T`, and hands the rest
to the JavaScript reader.  An `enum` is refused, because dropping it would
change the program.

The two settings of the JavaScript reader that a project needs -- the
workspace package names and the optional lowering of `async` -- are
answered here too, so that `pano port repo` reaches them through this file.
"""

from __future__ import annotations

from . import javascript_front


def read(source, filename="<ts>"):
    return javascript_front.read(javascript_front.strip_types(source, filename),
                                 filename.rsplit(".", 1)[0] + ".js")


def use_workspace(root):
    javascript_front.use_workspace(root)


def lower_async(flag=True):
    javascript_front.lower_async(flag)
