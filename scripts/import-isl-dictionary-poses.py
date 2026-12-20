"""Import BridgeConn's CC BY-SA ISL dictionary pose shards into avatar tracks.

The source tar files contain a precomputed MediaPipe pose-format track, its video,
and a transcript for each lexical item. This script reads only the pose and label,
normalizes the track into the SignSense avatar coordinate system, and writes the
derived tracks with the same CC BY-SA 4.0 license as the source.

Requires Python 3.10+ and pose-format (tested with 0.15.0).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import math
import re
import tarfile
import tempfile
import time
from pathlib import Path

import numpy as np
from pose_format import Pose


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "public/voice-demo"
SOURCE_NAME = "BridgeConn Sign Dictionary Dataset (ISL Bible Dictionary)"
SOURCE_SHORT = "BridgeConn Sign Dictionary, CC BY-SA 4.0"
SOURCE_URL = "https://huggingface.co/datasets/lakshmi0110/sign-dictionary-isl"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
FACE_KEYS = [
    "jawOpen", "mouthSmileLeft", "mouthSmileRight", "mouthPucker", "mouthFunnel",
    "mouthStretchLeft", "mouthStretchRight", "browInnerUp", "browDownLeft",
    "browDownRight", "eyeBlinkLeft", "eyeBlinkRight", "eyeWideLeft",
    "eyeWideRight", "cheekPuff",
]


def normalize_label(value: str) -> str:
    value = value.casefold().replace("’", "'").replace("_", " ").replace("-", " ").replace("'", "")
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return " ".join(value.split()).strip("-'")


def slug(value: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")[:48].rstrip("-") or "sign"
    return f"dictionary-{base}-{hashlib.sha1(value.encode('utf-8')).hexdigest()[:8]}.json"


def finite_point(row, confidence: float, minimum: float = 0.15) -> bool:
    if confidence < minimum or len(row) < 3:
        return False
    try:
        return all(math.isfinite(float(v)) for v in row[:3])
    except (TypeError, ValueError):
        return False


def make_track(pose: Pose) -> tuple[list[dict], float] | None:
    data = np.asarray(pose.body.data)
    conf = np.asarray(pose.body.confidence)
    if data.ndim != 4 or data.shape[1] != 1 or data.shape[2] < 576:
        return None
    data = data[:, 0]
    conf = conf[:, 0]
    fps = float(pose.body.fps or 25.0)
    width = float(pose.header.dimensions.width or 1920)

    # The first 33 landmarks are image-space pose; the next 468 are face;
    # then left hand, right hand, and 33 world-space pose landmarks.
    pose_lm = data[:, :33]
    pose_cf = conf[:, :33]
    shoulder_widths = []
    for f in range(len(data)):
        if pose_cf[f, 11] > 0.5 and pose_cf[f, 12] > 0.5:
            a, b = pose_lm[f, 11], pose_lm[f, 12]
            if finite_point(a, pose_cf[f, 11]) and finite_point(b, pose_cf[f, 12]):
                shoulder_widths.append(math.hypot(float(a[0] - b[0]), float(a[1] - b[1])))
    if not shoulder_widths:
        return None
    shoulder_px = float(np.median(shoulder_widths))
    if shoulder_px < 40:
        return None
    # Normalize camera-space coordinates to a typical 36 cm shoulder span.
    scale = 0.36 / shoulder_px

    def body_point(frame: int, landmark: int) -> list[float]:
        p = pose_lm[frame, landmark]
        hips = (pose_lm[frame, 23] + pose_lm[frame, 24]) * 0.5
        return [
            round(float((hips[0] - p[0]) * scale), 4),
            round(float((hips[1] - p[1]) * scale), 4),
            round(float(-(p[2] - hips[2]) * width * scale), 4),
        ]

    # Mirror the camera view and map the visible person's right side to the
    # avatar's left side, matching the established SignSense motion convention.
    avatar_sides = {
        "left": (12, 14, 16, 24, 522),
        "right": (11, 13, 15, 23, 501),
    }
    frames: list[dict] = []
    pose_hits = hand_hits = 0
    for i in range(len(data)):
        required = [11, 12, 23, 24]
        if not all(pose_cf[i, j] >= 0.25 and finite_point(pose_lm[i, j], pose_cf[i, j], 0.25) for j in required):
            continue
        pose_hits += 1
        hips = (pose_lm[i, 23] + pose_lm[i, 24]) * 0.5

        def mapped_body(j: int) -> list[float]:
            p = pose_lm[i, j]
            return [round(float((hips[0] - p[0]) * scale), 4),
                    round(float((hips[1] - p[1]) * scale), 4),
                    round(float(-(p[2] - hips[2]) * width * scale), 4)]

        body = {}
        for side, (shoulder, elbow, wrist, hip, _) in avatar_sides.items():
            s = mapped_body(shoulder)
            body[f"{side[0]}s"] = s
            if (pose_cf[i, elbow] >= 0.25 and pose_cf[i, wrist] >= 0.25
                    and finite_point(pose_lm[i, elbow], pose_cf[i, elbow], 0.25)
                    and finite_point(pose_lm[i, wrist], pose_cf[i, wrist], 0.25)):
                body[f"{side[0]}e"] = mapped_body(elbow)
                body[f"{side[0]}w"] = mapped_body(wrist)
            else:
                sign = 1 if side == "left" else -1
                body[f"{side[0]}e"] = [s[0] + sign * 0.04, s[1] - 0.27, s[2] - 0.01]
                body[f"{side[0]}w"] = [body[f"{side[0]}e"][0] + sign * 0.01,
                                      body[f"{side[0]}e"][1] - 0.25, body[f"{side[0]}e"][2] + 0.04]
            body[f"{side[0]}h"] = mapped_body(hip)

        # MediaPipe camera depth is noisy and often places the torso several
        # decimetres in front of the hip midpoint. The avatar solver uses these
        # anchors to rotate the spine, so preserve their vertical/side motion
        # but keep the torso plane upright. Arm depth remains available below.
        for anchor in ("ls", "rs", "lh", "rh"):
            body[anchor][2] = 0.0

        hands = {}
        hand_conf = {}
        for side, (_, _, _, _, start) in avatar_sides.items():
            landmarks = data[i, start:start + 21]
            weights = conf[i, start:start + 21]
            if len(landmarks) != 21 or not finite_point(landmarks[0], weights[0], 0.25):
                hands[side] = None
                hand_conf[side] = 0.0
                continue
            wrist = landmarks[0]
            points = []
            valid = True
            for p, weight in zip(landmarks, weights):
                if not finite_point(p, weight, 0.12):
                    valid = False
                    break
                points.append([round(float((wrist[0] - p[0]) * scale), 4),
                               round(float((wrist[1] - p[1]) * scale), 4),
                               round(float(-(p[2] - wrist[2]) * width * scale), 4)])
            hands[side] = points if valid else None
            hand_conf[side] = float(np.mean(weights)) if valid else 0.0
        if any(hands.values()):
            hand_hits += 1
        frames.append({"t": round((i / fps) * 1000), "body": body,
                       "left": hands["left"], "right": hands["right"],
                       "hw": {"left": round(hand_conf["left"], 3), "right": round(hand_conf["right"], 3)},
                       "head": [0, 0, 0, 1], "face": {key: 0 for key in FACE_KEYS}})

    pose_coverage = pose_hits / max(len(data), 1)
    hand_coverage = hand_hits / max(len(data), 1)
    score = 0.65 * pose_coverage + 0.35 * hand_coverage
    if len(frames) < 5 or pose_coverage < 0.6 or hand_coverage < 0.12:
        return None
    first = frames[0]["t"]
    for frame in frames:
        frame["t"] -= first
    return frames, score


def make_dwpose_track(payload: bytes) -> tuple[list[dict], float] | None:
    """Use DWPose's 2D body and finger landmarks when MediaPipe is incomplete."""
    with np.load(io.BytesIO(payload), allow_pickle=False) as data:
        points = np.asarray(data["frames"], dtype=float)
        confidence = np.asarray(data["confidences"], dtype=float)
    if points.ndim != 4 or points.shape[1:] != (1, 134, 2):
        return None
    points = points[:, 0]
    confidence = confidence[:, 0]
    fps = 25.0
    shoulder_widths = []
    for i in range(len(points)):
        a, b = points[i, 2], points[i, 5]
        if confidence[i, 2] > 0.2 and confidence[i, 5] > 0.2 and min(*a, *b) >= 0:
            shoulder_widths.append(math.hypot(float(a[0] - b[0]), float(a[1] - b[1])))
    if not shoulder_widths:
        return None
    scale = 0.36 / float(np.median(shoulder_widths))
    if not math.isfinite(scale) or scale <= 0:
        return None

    # DWPose 134-point layout: 18 body, 6 feet, 68 face, left hand (21), right hand (21).
    # As in the MediaPipe importer, mirror the camera and swap anatomical sides for the avatar.
    sides = {"left": (2, 3, 4, 8, 113), "right": (5, 6, 7, 11, 92)}
    frames: list[dict] = []
    pose_hits = hand_hits = 0
    for i in range(len(points)):
        lm = points[i]
        cf = confidence[i]
        required = [2, 5, 8, 11]
        if not all(cf[j] >= 0.2 and min(*lm[j]) >= 0 for j in required):
            continue
        pose_hits += 1
        hips = (lm[8] + lm[11]) * 0.5

        def body_point(index: int) -> list[float]:
            p = lm[index]
            return [round(float((hips[0] - p[0]) * scale), 4),
                    round(float((hips[1] - p[1]) * scale), 4), 0.0]

        body = {}
        hands = {}
        hand_weights = {}
        for side, (shoulder, elbow, wrist, hip, hand_start) in sides.items():
            s = body_point(shoulder)
            body[f"{side[0]}s"] = s
            if all(cf[j] >= 0.2 and min(*lm[j]) >= 0 for j in (elbow, wrist)):
                body[f"{side[0]}e"] = body_point(elbow)
                body[f"{side[0]}w"] = body_point(wrist)
            else:
                sign = 1 if side == "left" else -1
                body[f"{side[0]}e"] = [s[0] + sign * 0.04, s[1] - 0.27, 0.0]
                body[f"{side[0]}w"] = [body[f"{side[0]}e"][0] + sign * 0.01,
                                      body[f"{side[0]}e"][1] - 0.25, 0.04]
            body[f"{side[0]}h"] = body_point(hip)

            raw = lm[hand_start:hand_start + 21]
            weights = cf[hand_start:hand_start + 21]
            valid_points = (weights >= 0.12) & np.all(raw >= 0, axis=1)
            anchors = [0, 1, 5, 9, 13, 17]
            valid = (len(raw) == 21 and len(weights) == 21 and
                     bool(np.all(valid_points[anchors])) and int(valid_points.sum()) >= 12)
            if valid:
                wrist_point = raw[0]
                filled = raw.copy()
                for chain in ([1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12],
                              [13, 14, 15, 16], [17, 18, 19, 20]):
                    known = [j for j in chain if valid_points[j]]
                    for axis in range(2):
                        filled[chain, axis] = np.interp(chain, known,
                                                        [raw[j, axis] for j in known])
                hands[side] = [[round(float((wrist_point[0] - p[0]) * scale), 4),
                                round(float((wrist_point[1] - p[1]) * scale), 4), 0.0]
                               for p in filled]
                hand_weights[side] = round(float(np.mean(weights[valid_points]) * valid_points.sum() / 21), 3)
            else:
                hands[side] = None
                hand_weights[side] = 0.0
        if any(hands.values()):
            hand_hits += 1
        frames.append({"t": round(i / fps * 1000), "body": body,
                       "left": hands["left"], "right": hands["right"],
                       "hw": {"left": hand_weights["left"], "right": hand_weights["right"]},
                       "head": [0, 0, 0, 1], "face": {key: 0 for key in FACE_KEYS}})

    pose_coverage = pose_hits / max(len(points), 1)
    hand_coverage = hand_hits / max(len(points), 1)
    score = 0.65 * pose_coverage + 0.35 * hand_coverage
    if len(frames) < 5 or pose_coverage < 0.6 or hand_coverage < 0.12:
        return None
    first = frames[0]["t"]
    for frame in frames:
        frame["t"] -= first
    return frames, score


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Folder containing shard_*-train.tar files")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--replace", action="store_true", help="Replace existing matching signs")
    parser.add_argument("--retry-videos", action="store_true", help="Use MediaPipe on source videos when precomputed pose tracks fail")
    args = parser.parse_args()
    index_path = args.out / "sign-index.json"
    signs_dir = args.out / "signs"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    entries = {normalize_label(e["word"]): e for e in index["signs"]}
    source = {
        "name": SOURCE_NAME,
        "authors": "Bridge Connectivity Solutions Pvt. Ltd. (source project: Indian Sign Language Bible Dictionary)",
        "url": SOURCE_URL,
        "license": "Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)",
        "licenseUrl": LICENSE_URL,
        "changes": "Precomputed MediaPipe pose tracks were rescaled, mirrored to the SignSense avatar coordinate convention, and converted into avatar motion keyframes. Source videos are not redistributed.",
    }
    if source["name"] not in {s.get("name") for s in index.get("sources", [])}:
        index.setdefault("sources", []).append(source)
    for entry in entries.values():
        if entry.get("source") == SOURCE_SHORT and not entry.get("tracking"):
            entry["tracking"] = "MediaPipe 3D"

    video_extractor = pose_model = hands_model = None
    if args.retry_videos:
        import mediapipe as mp
        extractor_path = Path(__file__).with_name("prepare-isl-motion-library.py")
        spec = importlib.util.spec_from_file_location("isl_video_extractor", extractor_path)
        video_extractor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(video_extractor)
        pose_model = mp.solutions.pose.Pose(static_image_mode=False, model_complexity=1, smooth_landmarks=True,
                                            min_detection_confidence=0.55, min_tracking_confidence=0.55)
        hands_model = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=2, model_complexity=1,
                                               min_detection_confidence=0.5, min_tracking_confidence=0.5)

    best: dict[str, tuple[float, str, list[dict], str]] = {}
    shards = sorted(args.source_dir.glob("shard_*-train.tar"))
    if not shards:
        raise SystemExit(f"No shard_*-train.tar files found in {args.source_dir}")
    started = time.time()
    for shard_no, shard in enumerate(shards, 1):
        print(f"Reading {shard.name} ({shard_no}/{len(shards)})", flush=True)
        pending: dict[str, dict] = {}
        completed: set[str] = set()
        with tarfile.open(shard, mode="r:") as archive:
            for member in archive:
                name = Path(member.name).name
                sample_id, dot, suffix = name.partition(".")
                if not dot or not member.isfile() or sample_id in completed:
                    continue
                if suffix == "json":
                    try:
                        metadata = json.load(archive.extractfile(member))
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        continue
                    text = metadata.get("transcript", {}).get("text", "")
                    label = normalize_label(text)
                    if label:
                        if not args.replace and label in entries:
                            pending.pop(sample_id, None)
                            completed.add(sample_id)
                        else:
                            pending.setdefault(sample_id, {})["label"] = label
                elif suffix == "pose-dwpose.npz":
                    pending.setdefault(sample_id, {})["dwpose"] = archive.extractfile(member).read()
                elif suffix == "pose-mediapipe.pose":
                    pending.setdefault(sample_id, {})["pose"] = archive.extractfile(member).read()
                elif suffix == "mp4":
                    pending.setdefault(sample_id, {})["video"] = archive.extractfile(member).read()

                sample = pending.get(sample_id)
                if sample and sample.get("label") and sample.get("pose") and sample.get("dwpose"):
                    label = sample["label"]
                    method = "MediaPipe 3D"
                    try:
                        result = make_track(Pose.read(sample["pose"]))
                    except Exception as error:  # malformed pose samples do not stop other entries
                        print(f"MediaPipe skip {label}: {error}", flush=True)
                        result = None
                    if result is None:
                        try:
                            result = make_dwpose_track(sample["dwpose"])
                            if result:
                                method = "DWPose 2D fallback"
                        except Exception as error:  # malformed fallback data does not stop other entries
                            print(f"DWPose skip {label}: {error}", flush=True)
                    if result is None and video_extractor and sample.get("video"):
                        try:
                            video_frames, score = video_extractor.extract_candidate(sample["video"], pose_model, hands_model)
                            result = (video_frames, score) if video_frames else None
                            if result:
                                method = "MediaPipe video re-track"
                        except Exception as error:
                            print(f"Video re-track skip {label}: {error}", flush=True)
                    if result is not None:
                        frames, score = result
                        previous = best.get(label)
                        if previous is None or score > previous[0]:
                            best[label] = (score, sample_id, frames, method)
                    pending.pop(sample_id, None)
                    completed.add(sample_id)
            # A shard may omit one modality for a sample. Process whatever is available.
            for sample_id, sample in pending.items():
                label = sample.get("label")
                if not label:
                    continue
                result, method = None, "MediaPipe 3D"
                if sample.get("pose"):
                    try:
                        result = make_track(Pose.read(sample["pose"]))
                    except Exception as error:
                        print(f"MediaPipe skip {label}: {error}", flush=True)
                if result is None and sample.get("dwpose"):
                    try:
                        result = make_dwpose_track(sample["dwpose"])
                        if result:
                            method = "DWPose 2D fallback"
                    except Exception as error:
                        print(f"DWPose skip {label}: {error}", flush=True)
                if result is None and video_extractor and sample.get("video"):
                    try:
                        video_frames, score = video_extractor.extract_candidate(sample["video"], pose_model, hands_model)
                        result = (video_frames, score) if video_frames else None
                        if result:
                            method = "MediaPipe video re-track"
                    except Exception as error:
                        print(f"Video re-track skip {label}: {error}", flush=True)
                if result is not None:
                    frames, score = result
                    previous = best.get(label)
                    if previous is None or score > previous[0]:
                        best[label] = (score, sample_id, frames, method)
        print(f"  retained {len(best)} new candidate labels", flush=True)

    signs_dir.mkdir(parents=True, exist_ok=True)
    for label, (score, sample_id, frames, method) in sorted(best.items()):
        if not args.replace and label in entries:
            continue
        filename = slug(label)
        duration = frames[-1]["t"]
        payload = {"word": label, "frames": frames}
        target = signs_dir / filename
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=signs_dir, delete=False) as tmp:
            json.dump(payload, tmp, separators=(",", ":"), ensure_ascii=False)
            temp_path = Path(tmp.name)
        temp_path.replace(target)
        entries[label] = {
            "word": label, "file": filename, "duration": duration, "frames": len(frames),
            "source": SOURCE_SHORT, "license": "CC BY-SA 4.0", "topic": "Dictionary",
            "sourceVideo": f"BridgeConn dictionary sample {sample_id}", "tracking": method,
        }
        print(f"Added {label!r}: {len(frames)} frames, quality {score:.2f}", flush=True)

    index["signs"] = sorted(entries.values(), key=lambda entry: entry["word"])
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=index_path.parent, delete=False) as tmp:
        json.dump(index, tmp, indent=1, ensure_ascii=False)
        index_temp = Path(tmp.name)
    index_temp.replace(index_path)
    if pose_model:
        pose_model.close()
    if hands_model:
        hands_model.close()
    added = len(best)
    print(f"Library now has {len(entries)} entries; imported {added} dictionary tracks in {time.time() - started:.0f}s.")


if __name__ == "__main__":
    main()
