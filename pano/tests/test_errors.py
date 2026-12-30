from pano.errors import PanoRuntimeError, format_error


def test_format_error_with_location():
    err = PanoRuntimeError("boom", line=2, col=3)
    out = format_error(err, "a\nbbb\nc", "f.pn")
    assert "error: boom" in out
    assert "f.pn:2:3" in out
    assert "bbb" in out
    assert "^" in out


def test_format_error_without_location():
    err = PanoRuntimeError("boom")
    assert format_error(err, "", "f.pn") == "error: boom"
