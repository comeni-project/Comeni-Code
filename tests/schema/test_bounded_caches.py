"""#594: what the packages and the API keep between calls is bounded, so a dry run per pause in
typing cannot grow a worker without end."""

from code_schema import problem_file, variants


def test_problem_files_are_kept_in_a_bounded_cache() -> None:
    info = problem_file._run.cache_info()  # noqa: SLF001
    assert info.maxsize is not None and info.maxsize <= 1024


def test_variant_checks_are_kept_in_a_bounded_cache() -> None:
    info = variants._checked_by.cache_info()  # noqa: SLF001
    assert info.maxsize is not None and info.maxsize <= 1024
