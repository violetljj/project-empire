"""Run inside Blender to encode a precomposed image sequence with its bundled H.264 encoder."""

import sys
from pathlib import Path

import bpy


def main():
    directory, output, fps = sys.argv[sys.argv.index("--") + 1:]
    files = sorted(Path(directory).glob("*.bmp"))
    scene = bpy.context.scene
    strips = scene.sequence_editor_create().strips
    movie = strips.new_image("Blackwood Pass", str(files[0]), channel=1, frame_start=1)
    for path in files[1:]:
        movie.elements.append(path.name)
    scene.frame_start = 1
    scene.frame_end = len(files)
    render = scene.render
    render.use_sequencer = True
    render.resolution_percentage = 100
    render.resolution_x = movie.elements[0].orig_width
    render.resolution_y = movie.elements[0].orig_height
    movie.transform.scale_x = 1
    movie.transform.scale_y = 1
    render.fps = int(fps)
    render.image_settings.media_type = "VIDEO"
    render.image_settings.file_format = "FFMPEG"
    render.ffmpeg.format = "MPEG4"
    render.ffmpeg.codec = "H264"
    render.ffmpeg.constant_rate_factor = "HIGH"
    scene.view_settings.view_transform = "Standard"
    render.filepath = output
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
