import os
import numpy as np
import torch
from PIL import Image, ImageOps

try:
    from comfy_execution.graph import ExecutionBlocker
except Exception:
    ExecutionBlocker = None

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff")
VIDEO_EXT = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv",
             ".wmv", ".m4v", ".mpg", ".mpeg", ".ts", ".m2ts")


def _list_files(directory, exts):
    files = [
        f for f in os.listdir(directory)
        if f.lower().endswith(exts)
        and os.path.isfile(os.path.join(directory, f))
    ]
    files.sort()
    return files


def _apply_ext(fname, include_extension):
    return fname if include_extension else os.path.splitext(fname)[0]


def _load_image_tensor(path):
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)

    rgb = img.convert("RGB")
    arr = np.array(rgb).astype(np.float32) / 255.0
    image = torch.from_numpy(arr)[None, ]

    if "A" in img.getbands():
        m = np.array(img.getchannel("A")).astype(np.float32) / 255.0
        mask = 1.0 - torch.from_numpy(m)
    else:
        mask = torch.zeros((rgb.height, rgb.width), dtype=torch.float32)

    return image, mask.unsqueeze(0)


class LoadImageFromDirWithName:
    """폴더에서 이미지를 불러오면서 파일명을 STRING으로 함께 출력한다."""

    counters = {}

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "directory": ("STRING", {"default": ""}),
                "mode": (["incremental", "single_index"],),
                "index": ("INT", {"default": 0, "min": 0, "max": 9999999}),
                "include_extension": ("BOOLEAN", {"default": False}),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK", "STRING")
    RETURN_NAMES = ("image", "mask", "filename")
    FUNCTION = "load"
    CATEGORY = "image"

    def load(self, directory, mode, index, include_extension):
        directory = directory.strip().strip('"')
        if not os.path.isdir(directory):
            raise Exception(f"[FilenameLoader] 폴더를 찾을 수 없음: {directory}")

        files = _list_files(directory, IMAGE_EXT)
        if not files:
            raise Exception(f"[FilenameLoader] 이미지가 없음: {directory}")

        if mode == "incremental":
            i = self.counters.get(directory, 0) % len(files)
            self.counters[directory] = i + 1
        else:
            i = index % len(files)

        fname = files[i]
        path = os.path.join(directory, fname)
        image, mask = _load_image_tensor(path)

        return (image, mask, _apply_ext(fname, include_extension))

    @classmethod
    def IS_CHANGED(cls, directory, mode, index, include_extension):
        if mode == "incremental":
            return float("nan")
        return f"{directory}|{index}|{include_extension}"


class LoadVideoFilenameFromDir:
    """폴더 안 영상 파일들의 '이름'만 STRING으로 불러온다. (영상 자체는 로드하지 않음)"""

    counters = {}

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "directory": ("STRING", {"default": ""}),
                "mode": (["incremental", "single_index"],),
                "index": ("INT", {"default": 0, "min": 0, "max": 9999999}),
                "include_extension": ("BOOLEAN", {"default": False}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING", "INT")
    RETURN_NAMES = ("filename", "filepath", "count")
    FUNCTION = "get_name"
    CATEGORY = "video"

    def get_name(self, directory, mode, index, include_extension):
        directory = directory.strip().strip('"')
        if not os.path.isdir(directory):
            raise Exception(f"[VideoFilename] 폴더를 찾을 수 없음: {directory}")

        files = _list_files(directory, VIDEO_EXT)
        if not files:
            raise Exception(f"[VideoFilename] 영상 파일이 없음: {directory}")

        if mode == "incremental":
            i = self.counters.get(directory, 0) % len(files)
            self.counters[directory] = i + 1
        else:
            i = index % len(files)

        fname = files[i]
        full_path = os.path.join(directory, fname)

        return (_apply_ext(fname, include_extension), full_path, len(files))

    @classmethod
    def IS_CHANGED(cls, directory, mode, index, include_extension):
        if mode == "incremental":
            return float("nan")
        return f"{directory}|{index}|{include_extension}"


class RemoveColorPopFrames:
    """프레임 배치에서 주변과 색감이 튀는(color pop) 프레임을 자동/수동으로 잘라낸다."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "mode": (["auto", "trim_edges"],),
                "threshold": ("FLOAT", {"default": 0.05, "min": 0.0, "max": 1.0, "step": 0.005}),
                "max_remove": ("INT", {"default": 2, "min": 0, "max": 64}),
                "trim_first": ("INT", {"default": 0, "min": 0, "max": 64}),
                "trim_last": ("INT", {"default": 0, "min": 0, "max": 64}),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT", "INT", "STRING")
    RETURN_NAMES = ("images", "kept_count", "removed_count", "removed_indices")
    FUNCTION = "process"
    CATEGORY = "video"

    def process(self, images, mode, threshold, max_remove, trim_first, trim_last):
        n = images.shape[0]
        if n <= 1:
            return (images, n, 0, "")

        remove = set()

        if mode == "trim_edges":
            for i in range(min(trim_first, n)):
                remove.add(i)
            for i in range(min(trim_last, n)):
                remove.add(n - 1 - i)
        else:  # auto
            colors = images.mean(dim=(1, 2))  # [N, 3] 프레임별 평균 색
            dev = torch.zeros(n)
            for i in range(n):
                if i == 0:
                    ref = colors[1]
                elif i == n - 1:
                    ref = colors[n - 2]
                else:
                    ref = (colors[i - 1] + colors[i + 1]) * 0.5
                dev[i] = (colors[i] - ref).abs().mean()

            order = torch.argsort(dev, descending=True).tolist()
            for idx in order:
                if len(remove) >= max_remove:
                    break
                if dev[idx].item() > threshold:
                    remove.add(idx)
                else:
                    break  # 내림차순이므로 임계값 아래면 이후도 전부 아래

        keep = [i for i in range(n) if i not in remove]
        if not keep:  # 전부 제거되는 안전장치
            keep = list(range(n))
            remove = set()

        out = images[torch.tensor(keep, dtype=torch.long)]
        removed_str = ",".join(str(i) for i in sorted(remove))
        return (out, len(keep), len(remove), removed_str)


MAX_ROUTER_SLOTS = 32


class BooleanImageRouter:
    """이미지 N개를 받아 boolean으로 어느 그룹을 내보낼지 결정한다.

    true_count = K  ->  image1..K = 'true 그룹', K+1..N = 'false 그룹'
    boolean=True  -> true 그룹 이미지를 같은 번호 출력으로 내보내고 나머지는 차단
    boolean=False -> false 그룹 이미지를 내보내고 나머지는 차단
    입력/출력 소켓은 JS가 연결한 만큼만 보이도록 관리한다.
    """

    @classmethod
    def INPUT_TYPES(cls):
        optional = {f"image{k}": ("IMAGE",) for k in range(1, MAX_ROUTER_SLOTS + 1)}
        return {
            "required": {
                "boolean": ("BOOLEAN", {"default": True}),
                "true_count": ("INT", {"default": 1, "min": 0, "max": MAX_ROUTER_SLOTS}),
            },
            "optional": optional,
        }

    RETURN_TYPES = tuple(["IMAGE"] * MAX_ROUTER_SLOTS)
    RETURN_NAMES = tuple(f"image{k}" for k in range(1, MAX_ROUTER_SLOTS + 1))
    FUNCTION = "route"
    CATEGORY = "image"

    def route(self, boolean, true_count, **kwargs):
        out = []
        for k in range(1, MAX_ROUTER_SLOTS + 1):
            img = kwargs.get(f"image{k}", None)
            in_true_group = k <= true_count
            selected = (boolean and in_true_group) or ((not boolean) and (not in_true_group))
            if selected and img is not None:
                out.append(img)
            elif ExecutionBlocker is not None:
                out.append(ExecutionBlocker(None))
            else:
                out.append(None)
        return tuple(out)


class ImageSwitchBoolean:
    """이미지 두 장 중 boolean 값에 따라 하나만 출력한다."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "boolean": ("BOOLEAN", {"default": True}),
                "image_true": ("IMAGE",),
                "image_false": ("IMAGE",),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "switch"
    CATEGORY = "image"

    def switch(self, boolean, image_true, image_false):
        return (image_true if boolean else image_false,)


NODE_CLASS_MAPPINGS = {
    "LoadImageFromDirWithName": LoadImageFromDirWithName,
    "LoadVideoFilenameFromDir": LoadVideoFilenameFromDir,
    "RemoveColorPopFrames": RemoveColorPopFrames,
    "BooleanImageRouter": BooleanImageRouter,
    "ImageSwitchBoolean": ImageSwitchBoolean,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LoadImageFromDirWithName": "Load Image From Dir (+Filename)",
    "LoadVideoFilenameFromDir": "Load Video Filename From Dir",
    "RemoveColorPopFrames": "Remove Color Pop Frames",
    "BooleanImageRouter": "Boolean Image Router",
    "ImageSwitchBoolean": "Image Switch (Boolean)",
}

WEB_DIRECTORY = "./web"
