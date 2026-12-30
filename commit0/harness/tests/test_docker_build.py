from pathlib import Path
from typing import Any

import pytest

from commit0.harness.docker_build import BuildImageError, build_image


def test_failed_build_raises(tmp_path: Path) -> None:
    """Verify that a build that Docker gives up on is not reported as successful."""

    class Client:
        class api:
            @staticmethod
            def build(**_: Any) -> list[dict]:
                return [{"stream": "Step 1/2 : FROM x"}, {"error": "no space left"}]

    client: Any = Client()
    with pytest.raises(BuildImageError, match="no space left"):
        build_image("x:v0", {}, "FROM x", "linux/x86_64", client, tmp_path)
