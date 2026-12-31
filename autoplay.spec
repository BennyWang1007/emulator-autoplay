# Builds autoplay.exe in the project folder, next to the card images, which it needs:
#     python -m PyInstaller autoplay.spec --distpath . --workpath output/exe/build
import tomllib

tos = "autoplay/games/tos"
thunder = "autoplay/games/thunder_fighter"
with open(f"{SPECPATH}/{thunder}/assets/templates.toml", "rb") as file:
    thunder_images = {entry.get("image", f"{name}.png") for name, entry in tomllib.load(file)["templates"].items()}
a = Analysis(
    ["main.py"],
    pathex=[SPECPATH],
    datas=[
        # Not the whole folder: assets/screenshots holds screenshots with private information
        (f"{tos}/assets/*.png", f"{tos}/assets"),
        (f"{tos}/assets/*.toml", f"{tos}/assets"),
        (f"{tos}/profiles", f"{tos}/profiles"),
        (f"{tos}/card_names.json", tos),
        # Only the images in use: the folder also holds debug screenshots
        (f"{thunder}/assets/templates.toml", f"{thunder}/assets"),
        *((f"{thunder}/assets/{image}", f"{thunder}/assets") for image in sorted(thunder_images)),
        (f"{thunder}/assets/stages", f"{thunder}/assets/stages"),
        ("autoplay/gui/static", "autoplay/gui/static"),
    ],
    # Imported only when they are needed, where PyInstaller may miss them
    hiddenimports=["autoplay.gui.server", "autoplay.gui.window", "autoplay.core.window"],
    # For other games, exporting images and drawing; the window needs none of it
    excludes=["UnityPy", "autoplay.games.battle_cats", "autoplay.games.candy_crush", "tkinter", "matplotlib", "pytest"],
)
a.binaries = [item for item in a.binaries if "opencv_videoio_ffmpeg" not in item[0]]     # only for videos
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name="autoplay", console=False, upx=False)
