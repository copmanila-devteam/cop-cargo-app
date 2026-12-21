"""Read the newest lines of the Apache logs for the Server logs page. Read only: nothing is written to the database."""
import os

DEFAULT_LINE_COUNT = 200
LINE_COUNT_CHOICES = (100, 200, 500)  # the page may ask for one of these
MAX_READ_BYTES = 256 * 1024  # only the end of a file is read, however big the log grows


def requested_line_count(text):
    """The line count asked for, or the default when it is missing or not one of the choices."""
    try:
        line_count = int(text)
    except (TypeError, ValueError):
        return DEFAULT_LINE_COUNT
    return line_count if line_count in LINE_COUNT_CHOICES else DEFAULT_LINE_COUNT


def read_last_lines(path, line_count):
    """The newest line_count lines of the file at path, read from at most MAX_READ_BYTES at its end."""
    with open(path, "rb") as log_file:
        log_file.seek(0, os.SEEK_END)
        file_size = log_file.tell()
        start = max(0, file_size - MAX_READ_BYTES)
        log_file.seek(start)
        raw_text = log_file.read(file_size - start)
    lines = raw_text.decode("utf-8", errors="replace").splitlines()
    if start > 0:
        lines = lines[1:]  # the first line may begin before the bytes read, so it is dropped
    return lines[-line_count:]
