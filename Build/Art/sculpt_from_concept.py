"""Reconstruct the approved cutouts locally for sculpting and retopology in Blender."""
import argparse
from functools import partial
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import torch
import trimesh


project = Path(__file__).resolve().parents[2]
runtime = project / "Saved/ArtTools"
sys.path.insert(0, str(runtime / "TripoSG"))
from triposg.pipelines.pipeline_triposg import TripoSGPipeline


def reference(path):
    image = Image.open(path).convert("RGBA")
    region = image.getchannel("A").point(lambda a: 255 if a >= 26 else 0).getbbox()
    image = image.crop(region)
    side = int(max(image.size) / .88)
    white = Image.new("RGB", (side, side), "white")
    white.paste(image, ((side-image.width)//2, (side-image.height)//2), image.getchannel("A"))
    return white.resize((768, 768), Image.Resampling.LANCZOS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("subjects", nargs="+")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    destination = project / "Saved/SculptSource"
    destination.mkdir(parents=True, exist_ok=True)
    pipe = TripoSGPipeline.from_pretrained(str(runtime/"weights"), torch_dtype=torch.float16, local_files_only=True)
    pipe.to("cuda")
    pipe.vae._decode = partial(pipe.vae._decode, num_chunks=12288)
    print("SCULPT_DEVICE", torch.cuda.get_device_name(), flush=True)
    with torch.inference_mode():
        for subject in args.subjects:
            source = project / "ExternalArt/ConceptArt/NorthBridge/ModelInputs" / (subject+".png")
            image = reference(source)
            result = pipe(image=image, generator=torch.Generator(device="cuda").manual_seed(args.seed),
                          num_inference_steps=50, guidance_scale=7., num_tokens=2048, use_flash_decoder=False,
                          dense_octree_depth=6, hierarchical_octree_depth=9)
            vertices, triangles = result.samples[0]
            mesh = trimesh.Trimesh(np.asarray(vertices, dtype=np.float32), triangles, process=True)
            mesh.export(destination / (subject+".ply"))
            print("SCULPT_SOURCE", subject, len(mesh.vertices), len(mesh.faces),
                  np.round(mesh.bounds, 3).tolist(), flush=True)
            del result, mesh
            torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
