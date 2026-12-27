"""Old import location, kept so existing scripts keep working. New code imports from autoplay.core."""
from cv2.typing import MatLike  # noqa: F401
from ppadb.device import Device as AdbDevice  # noqa: F401

from autoplay.core.geometry import Box  # noqa: F401
from autoplay.core.legacy import *  # noqa: F401, F403
from autoplay.core.script_tool import *  # noqa: F401, F403
from autoplay.core.templates import Template  # noqa: F401
