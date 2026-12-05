"""Shared HTTP/SSE helpers for calling Hugging Face Gradio 5 Spaces (stdlib-only)."""

from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request
import uuid


class SpaceCancelledError(Exception):
    """Raised when an active Gradio Space job is cancelled by the caller."""


class SpaceQuotaError(RuntimeError):
    """Raised when a Hugging Face ZeroGPU Space reports an exceeded GPU run quota."""


def build_auth_headers(hf_token: Optional[str] = None) -> Dict[str, str]:
    """Builds optional Bearer authorization headers for Hugging Face Spaces."""
    if hf_token and hf_token.strip():
        return {"Authorization": f"Bearer {hf_token.strip()}"}
    return {}


def make_gradio_file_data(
    space_url: str,
    remote_path: str,
    orig_name: str,
    size: int,
    mime_type: str,
) -> Dict[str, Any]:
    """Builds a complete Gradio 5 FileData dictionary for uploaded media."""
    base = space_url.rstrip("/")
    return {
        "path": remote_path,
        "url": f"{base}/gradio_api/file={urllib.parse.quote(remote_path, safe='/:')}",
        "orig_name": orig_name,
        "size": size,
        "mime_type": mime_type,
        "meta": {"_type": "gradio.FileData"},
    }


def _open_url(req: urllib.request.Request, timeout: int):
    """Executes a urllib request and surfaces HTTP response details on error."""
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {req.full_url}: {detail}") from exc


def upload_to_gradio_space(
    space_url: str,
    data: bytes,
    filename: str,
    mime_type: str,
    hf_token: Optional[str] = None,
    timeout: int = 120,
) -> str:
    """Uploads binary data to a Gradio 5 Space and returns the remote temp file path."""
    base = space_url.rstrip("/")
    boundary = f"----ExamDetectiveBoundary{uuid.uuid4().hex}"
    safe_name = filename.replace('"', "")
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="files"; filename="{safe_name}"\r\n'
        f"Content-Type: {mime_type}\r\n\r\n"
    ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")

    token_candidates = [hf_token, None] if (hf_token and hf_token.strip()) else [None]
    last_exc: Optional[Exception] = None
    for tok in token_candidates:
        headers = {
            **build_auth_headers(tok),
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        }
        req = urllib.request.Request(
            f"{base}/gradio_api/upload",
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with _open_url(req, timeout=timeout) as resp:
                uploaded = json.loads(resp.read().decode("utf-8"))
            if isinstance(uploaded, list) and uploaded and isinstance(uploaded[0], str):
                return uploaded[0]
            raise RuntimeError(f"Unexpected upload response from {base}: {uploaded!r}")
        except Exception as exc:
            last_exc = exc

    raise RuntimeError(str(last_exc) if last_exc else f"Upload failed on {base}")


def _call_gradio_sse_once(
    space_url: str,
    fn_name: str,
    payload_data: List[Any],
    hf_token: Optional[str],
    timeout: int,
    cancel_check: Optional[Callable[[], bool]],
    progress_cb: Optional[Callable[[float], None]],
) -> List[Any]:
    base = space_url.rstrip("/")
    headers = {**build_auth_headers(hf_token), "Content-Type": "application/json"}
    body = json.dumps({"data": payload_data}).encode("utf-8")

    start_time = time.monotonic()
    submit_req = urllib.request.Request(
        f"{base}/gradio_api/call/{fn_name}",
        data=body,
        headers=headers,
        method="POST",
    )
    with _open_url(submit_req, timeout=60) as submit_resp:
        submit_json = json.loads(submit_resp.read().decode("utf-8"))

    event_id = submit_json.get("event_id")
    if not event_id:
        raise RuntimeError(f"Missing event_id from {base}/gradio_api/call/{fn_name}")

    sse_headers = {**build_auth_headers(hf_token), "Accept": "text/event-stream"}
    sse_req = urllib.request.Request(
        f"{base}/gradio_api/call/{fn_name}/{event_id}",
        headers=sse_headers,
        method="GET",
    )
    with _open_url(sse_req, timeout=timeout) as sse_resp:
        current_event: Optional[str] = None

        for raw_bytes in sse_resp:
            if cancel_check and cancel_check():
                raise SpaceCancelledError("Generation cancelled by user.")

            elapsed = time.monotonic() - start_time
            if elapsed > timeout:
                raise TimeoutError(f"Gradio Space {base} timed out after {timeout}s.")

            line = raw_bytes.decode("utf-8", errors="replace").strip()
            if not line:
                continue

            if line.startswith("event:"):
                current_event = line[6:].strip()
                continue

            if not line.startswith("data:"):
                continue

            raw_data = line[5:].strip()
            if current_event == "heartbeat":
                if progress_cb:
                    # Smoothly advance within [0.08, 0.85] on heartbeats so UI shows steady motion.
                    approx = min(0.85, 0.08 + (elapsed / max(timeout * 0.35, 15.0)) * 0.72)
                    progress_cb(approx)
                continue

            if current_event == "error":
                _raise_sse_error(base, fn_name, raw_data)

            if current_event == "complete":
                parsed = json.loads(raw_data)
                if progress_cb:
                    progress_cb(1.0)
                if not isinstance(parsed, list):
                    raise RuntimeError(f"Expected list output from {base}, got {type(parsed).__name__}")
                return parsed

    raise RuntimeError(f"SSE stream ended without a complete event from {base}/gradio_api/call/{fn_name}")


def _raise_sse_error(space_url: str, fn_name: str, raw_data: str) -> None:
    """Translates Gradio SSE error payloads into clear user-actionable exceptions."""
    message = raw_data
    title = ""
    try:
        parsed = json.loads(raw_data)
        if isinstance(parsed, dict):
            title = str(parsed.get("title") or "")
            message = str(parsed.get("error") or parsed.get("message") or raw_data)
    except (ValueError, TypeError):
        pass

    combined = f"{title} {message}".lower()
    if "zerogpu" in combined or "quota" in combined or "runs limit" in combined:
        raise SpaceQuotaError(
            "Hugging Face ZeroGPU free GPU quota is temporarily exhausted for this token/IP. "
            "Please wait for ZeroGPU quota cooldown or use an HF PRO token in HUGGINGFACE_API_KEY."
        )
    if raw_data.strip().lower() == "null":
        raise RuntimeError(
            f"Gradio Space {space_url} ({fn_name}) could not run (ZeroGPU quota or temporary worker error)."
        )
    raise RuntimeError(f"Gradio Space {space_url} error ({fn_name}): {message}")


def call_gradio_space_sse(
    space_url: str,
    fn_name: str,
    payload_data: List[Any],
    hf_token: Optional[str] = None,
    timeout: int = 300,
    cancel_check: Optional[Callable[[], bool]] = None,
    progress_cb: Optional[Callable[[float], None]] = None,
    fallback_anonymous: bool = True,
) -> List[Any]:
    """
    Submits a Gradio 5 Space `/gradio_api/call/{fn_name}` job and streams SSE until completion.

    If an authenticated HF ZeroGPU call fails (e.g., per-token quota/null error), automatically
    retries anonymously when `fallback_anonymous` is enabled.
    """
    token_candidates: List[Optional[str]] = (
        [hf_token, None] if (fallback_anonymous and hf_token and hf_token.strip()) else [hf_token]
    )
    last_exc: Optional[Exception] = None
    quota_exc: Optional[SpaceQuotaError] = None

    for tok in token_candidates:
        try:
            return _call_gradio_sse_once(
                space_url=space_url,
                fn_name=fn_name,
                payload_data=payload_data,
                hf_token=tok,
                timeout=timeout,
                cancel_check=cancel_check,
                progress_cb=progress_cb,
            )
        except SpaceCancelledError:
            raise
        except SpaceQuotaError as qexc:
            quota_exc = qexc
            last_exc = qexc
        except Exception as exc:
            last_exc = exc

    if quota_exc is not None:
        raise quota_exc
    raise RuntimeError(str(last_exc) if last_exc else f"Call failed on {space_url}")


def _extract_file_url(space_url: str, file_obj_or_url: Any) -> str:
    """Resolves a Gradio FileData dictionary or raw URL into a downloadable URL."""
    base = space_url.rstrip("/")
    if isinstance(file_obj_or_url, str):
        if file_obj_or_url.startswith("http://") or file_obj_or_url.startswith("https://"):
            return file_obj_or_url
        return f"{base}/gradio_api/file={urllib.parse.quote(file_obj_or_url, safe='/:')}"

    if isinstance(file_obj_or_url, dict):
        # Gradio Video components wrap FileData inside {"video": {...}, "subtitles": ...}
        if "video" in file_obj_or_url and isinstance(file_obj_or_url["video"], dict):
            return _extract_file_url(space_url, file_obj_or_url["video"])
        url = file_obj_or_url.get("url")
        if isinstance(url, str) and url:
            return url
        path = file_obj_or_url.get("path")
        if isinstance(path, str) and path:
            return f"{base}/gradio_api/file={urllib.parse.quote(path, safe='/:')}"

    raise RuntimeError(f"Could not extract file URL from Gradio output: {file_obj_or_url!r}")


def download_gradio_file(
    space_url: str,
    file_obj_or_url: Any,
    hf_token: Optional[str] = None,
    timeout: int = 120,
) -> bytes:
    """Downloads a file artifact produced by a Gradio 5 Space."""
    download_url = _extract_file_url(space_url, file_obj_or_url)
    token_candidates = [hf_token, None] if (hf_token and hf_token.strip()) else [None]
    last_exc: Optional[Exception] = None
    for tok in token_candidates:
        req = urllib.request.Request(download_url, headers=build_auth_headers(tok), method="GET")
        try:
            with _open_url(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:
            last_exc = exc

    raise RuntimeError(str(last_exc) if last_exc else f"Download failed: {download_url}")
