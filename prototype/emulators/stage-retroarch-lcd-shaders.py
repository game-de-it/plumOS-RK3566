#!/usr/bin/env python3
"""Stage the original LCD shaders and their Slang ports from pinned sources."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


PACKS = (
    ("gba-native-lcd", "c56538df085dafd76b9e2a164ebe08f4d1c46c1b", "variants", "gba-reflective-v2"),
    ("mgb-native-lcd", "ef2950f731aebb36f9aa5c17d9225e7d418a144c", "shader-only", "mgb-grain-fade"),
)


def to_slang(source: str, feedback_pass: int) -> str:
    """Translate the RetroArch GLSL interface and leave the LCD math intact."""
    header, stages = source.split("#if defined(VERTEX)\n", 1)
    vertex, fragment = stages.split("#elif defined(FRAGMENT)\n", 1)
    fragment, ending = fragment.rsplit("#endif", 1)
    if ending.strip():
        raise ValueError("Unexpected code after GLSL stages")
    vertex = (vertex.replace("attribute vec4 VertexCoord;", "layout(location = 0) in vec4 VertexCoord;")
                    .replace("attribute vec4 TexCoord;", "layout(location = 1) in vec2 TexCoord;")
                    .replace("varying vec2", "layout(location = 0) out vec2")
                    .replace("uniform mat4 MVPMatrix;", ""))
    fragment = re.sub(r"#ifdef GL_ES\n(?:#ifdef GL_FRAGMENT_PRECISION_HIGH\n)?"
                      r"precision highp float;\n(?:#else\nprecision mediump float;\n#endif\n)?"
                      r"#endif\n", "", fragment)
    fragment = fragment.replace("varying vec2", "layout(location = 0) in vec2")

    samplers = {"Texture": "Source", "PrevTexture": "OriginalHistory1",
                "FeedbackTexture": f"PassFeedback{feedback_pass}", "RGBLUT": "RGBLUT"}
    sizes = {"TextureSize": "SourceSize", "InputSize": "SourceSize", "OutputSize": "OutputSize",
             "PrevTextureSize": "OriginalHistorySize1", "FeedbackTextureSize": f"PassFeedbackSize{feedback_pass}"}
    constants = {"mat4 MVP"}
    textures = []
    defines = []
    for kind, name in re.findall(r"^uniform (\w+) (\w+);$", fragment, re.MULTILINE):
        if kind == "sampler2D":
            semantic = samplers[name]
            textures.append(semantic)
            if name != semantic:
                defines.append(f"#define {name} {semantic}")
        elif kind == "vec2":
            semantic = sizes[name]
            constants.add(f"vec4 {semantic}")
            defines.append(f"#define {name} (global.{semantic}.xy)")
        elif kind == "vec3" and name == "Accelerometer":
            # Matches the upstream shader-only static lighting mode.
            defines.append("#define Accelerometer vec3(0.0)")
        elif kind == "float":
            if not re.search(rf"^#pragma parameter {name}\b", header, re.MULTILINE):
                raise ValueError(f"Missing pragma for {name}")
            constants.add(f"float {name}")
            defines.append(f"#define {name} global.{name}")
        else:
            raise ValueError(f"Unexpected uniform {kind} {name}")

    fragment = re.sub(r"^uniform \w+ \w+;\n", "", fragment, flags=re.MULTILINE)
    fragment = fragment.replace("texture2D(", "texture(").replace("gl_FragColor", "FragColor")
    fragment_bindings = ["layout(location = 0) out vec4 FragColor;"]
    fragment_bindings += [f"layout(set = 0, binding = {binding}) uniform sampler2D {name};"
                          for binding, name in enumerate(textures, start=1)]
    return ("#version 450\n\n" + header + "layout(std140, set = 0, binding = 0) uniform UBO {\n"
            + "".join(f"    {member};\n" for member in sorted(constants))
            + "} global;\n\n#pragma stage vertex\n" + vertex.replace("MVPMatrix *", "global.MVP *")
            + "\n#pragma stage fragment\n" + "\n".join(fragment_bindings + defines)
            + "\n\n" + fragment.lstrip())


def stage_pack(root: Path, checkout: Path, name: str, revision: str, directory: str, preset_name: str) -> None:
    target = root / name
    target.mkdir(parents=True, exist_ok=True)
    original = checkout / directory
    preset = (original / f"{preset_name}.glslp").read_text()
    feedback_pass = int(re.search(r'^feedback_pass = "(\d+)"$', preset, re.MULTILINE)[1])
    shader_names = re.findall(r'^shader\d+ = "([^"/]+)\.glsl"$', preset, re.MULTILINE)
    if len(shader_names) != int(re.search(r'^shaders = "(\d+)"$', preset, re.MULTILINE)[1]):
        raise ValueError(f"Unexpected preset layout for {name}")
    for shader_name in shader_names:
        source = original / f"{shader_name}.glsl"
        shutil.copyfile(source, target / source.name)
        (target / f"{shader_name}.slang").write_text(to_slang(source.read_text(), feedback_pass))
    for texture in re.findall(r'^\w+ = "([^"/]+\.png)"$', preset, re.MULTILINE):
        shutil.copyfile(original / texture, target / texture)
    (target / f"{preset_name}.glslp").write_text(preset)
    (target / f"{preset_name}.slangp").write_text(
        re.sub(r'^(shader\d+ = ".+)\.glsl"$', r'\1.slang"', preset, flags=re.MULTILINE)
    )
    shutil.copyfile(checkout / "LICENSE", target / "LICENSE")
    (target / "SOURCE").write_text(f"https://github.com/game-de-it/{name}\n{revision}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--sources", type=Path, help="Reuse local checkouts at the pinned revisions")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="plumos-lcd-") as work:
        for name, revision, directory, preset in PACKS:
            if args.sources is None:
                checkout = Path(work) / name
                subprocess.run(["git", "init", "-q", checkout], check=True)
                subprocess.run(["git", "-C", checkout, "fetch", "-q", "--depth=1",
                                f"https://github.com/game-de-it/{name}.git", revision], check=True)
                subprocess.run(["git", "-C", checkout, "checkout", "-q", "--detach", "FETCH_HEAD"], check=True)
            else:
                checkout = args.sources / name
            head = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
            if head != revision:
                raise SystemExit(f"{name}: expected {revision}, got {head}")
            stage_pack(args.destination, checkout, name, revision, directory, preset)


if __name__ == "__main__":
    main()
