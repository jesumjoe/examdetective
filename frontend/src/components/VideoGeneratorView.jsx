import React, { useEffect, useRef, useState } from 'react';
import {
  Video,
  Sparkles,
  Download,
  Trash2,
  RefreshCw,
  SlidersHorizontal,
  ChevronDown,
  ChevronUp,
  AlertCircle,
  Copy,
  Check,
  Wand2,
  XCircle,
  Volume2,
  VolumeX,
  Film,
  Maximize2,
  BookOpen,
  CheckCircle2,
  FileUp,
  History,
  KeyRound,
} from 'lucide-react';

const SAMPLE_VIDEO_PROMPTS = [
  {
    label: 'Study Explainer',
    prompt: 'Create a visual animated explanation of the core architecture and workflow in my linked study notes',
    audioPrompt: 'Clear spoken explanation of the topic with calm subtle background ambience',
  },
  {
    label: 'Ocean Cliffs',
    prompt:
      'Cinematic aerial drone shot gliding over turquoise ocean waves crashing against dark volcanic cliffs at golden sunset, swirling sea mist, smooth camera motion',
    audioPrompt:
      'Powerfully crashing ocean waves against rocks, steady coastal breeze, distant seabirds',
  },
  {
    label: 'Cyberpunk Rain',
    prompt:
      'Neon-lit futuristic Tokyo alleyway at night in steady rainfall, vibrant pink and cyan reflections shimmering in puddles, slow forward dolly shot',
    audioPrompt:
      'Steady rain pouring on asphalt, soft urban neon hum, distant city ambience',
  },
  {
    label: 'Steam Train',
    prompt:
      'Vintage steam locomotive crossing a stone arch viaduct over an autumn mountain valley, thick white steam billowing into crisp air, tracking shot',
    audioPrompt:
      'Rhythmic steam engine chugging, metallic rail clacks, resonant train whistle echoing across valley',
  },
];

const ASPECT_OPTIONS = [
  { value: 'landscape', label: 'Landscape (16:11)', dims: '704×512' },
  { value: 'square', label: 'Square (1:1)', dims: '512×512' },
  { value: 'portrait', label: 'Portrait (11:16)', dims: '512×704' },
];

export default function VideoGeneratorView({
  filesCount = 0,
  selectedFiles = [],
  uploading = false,
  onFilesUpload,
  onOpenHistory,
  aiStudioConnected = false,
  onOpenAiStudio,
}) {
  const [prompt, setPrompt] = useState('');
  const [audioPrompt, setAudioPrompt] = useState('');
  const [includeAudio, setIncludeAudio] = useState(true);
  const [aspectRatio, setAspectRatio] = useState('landscape');

  const [showAdvanced, setShowAdvanced] = useState(false);
  const [negativePrompt, setNegativePrompt] = useState('');
  const [audioNegativePrompt, setAudioNegativePrompt] = useState('');
  const [seed, setSeed] = useState('');

  const [craftingScript, setCraftingScript] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [jobId, setJobId] = useState(null);
  const [jobProgress, setJobProgress] = useState({
    status: 'queued',
    progress_percent: 0,
    stage_label: '',
    elapsed_seconds: 0,
  });

  const [error, setError] = useState(null);
  const [currentVideo, setCurrentVideo] = useState(null);
  const [videos, setVideos] = useState([]);
  const [isLoadingGallery, setIsLoadingGallery] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  const pollIntervalRef = useRef(null);
  const activeFilenames = selectedFiles.map((p) => p.split(/[\\/]/).pop());

  const stopPolling = () => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
  };

  const fetchGallery = async (selectLatest = false) => {
    setIsLoadingGallery(true);
    try {
      const res = await fetch('/api/videos');
      if (!res.ok) {
        throw new Error(`Failed to fetch video gallery (${res.status})`);
      }
      const data = await res.json();
      const list = Array.isArray(data.videos) ? data.videos : [];
      setVideos(list);
      if (selectLatest && list.length > 0) {
        setCurrentVideo(list[0]);
      } else if (!currentVideo && list.length > 0) {
        setCurrentVideo(list[0]);
      }
    } catch (err) {
      console.error('Error loading video gallery:', err);
    } finally {
      setIsLoadingGallery(false);
    }
  };

  useEffect(() => {
    fetchGallery(false);
    return () => stopPolling();
  }, []);

  const pollJobStatus = (activeJobId) => {
    stopPolling();
    pollIntervalRef.current = setInterval(async () => {
      try {
        const res = await fetch(`/api/videos/jobs/${activeJobId}`);
        if (!res.ok) {
          throw new Error(`Polling error (${res.status})`);
        }
        const statusData = await res.json();
        setJobProgress({
          status: statusData.status,
          progress_percent: statusData.progress_percent ?? 0,
          stage_label: statusData.stage_label || 'Processing...',
          elapsed_seconds: statusData.elapsed_seconds ?? 0,
        });

        if (statusData.status === 'completed' && statusData.result) {
          stopPolling();
          setIsGenerating(false);
          setJobId(null);
          setCurrentVideo(statusData.result);
          setVideos((prev) => {
            const filtered = prev.filter((v) => v.video_id !== statusData.result.video_id);
            return [statusData.result, ...filtered];
          });
        } else if (statusData.status === 'failed') {
          stopPolling();
          setIsGenerating(false);
          setJobId(null);
          setError(statusData.error || 'Video generation failed.');
        } else if (statusData.status === 'cancelled') {
          stopPolling();
          setIsGenerating(false);
          setJobId(null);
        }
      } catch (err) {
        stopPolling();
        setIsGenerating(false);
        setJobId(null);
        setError(err.message || 'Lost connection while tracking video progress.');
      }
    }, 500);
  };

  const handleCraftBriefFromNotes = async () => {
    if (selectedFiles.length === 0 || craftingScript || isGenerating) return;
    setError(null);
    setCraftingScript(true);
    try {
      const res = await fetch('/api/study/ground-prompt', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode: 'video',
          prompt: prompt.trim(),
          audio_prompt: audioPrompt.trim() || null,
          selected_files: selectedFiles,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Could not extract video brief from study notes.');
      }
      if (data.prompt) setPrompt(data.prompt);
      if (data.audio_prompt) {
        setAudioPrompt(data.audio_prompt);
        setIncludeAudio(true);
      }
    } catch (err) {
      setError(err.message || 'Failed to craft study script.');
    } finally {
      setCraftingScript(false);
    }
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    const cleanPrompt = prompt.trim();
    if ((!cleanPrompt && selectedFiles.length === 0) || isGenerating) return;

    setError(null);
    setIsGenerating(true);
    setJobProgress({
      status: 'queued',
      progress_percent: 3,
      stage_label:
        selectedFiles.length > 0
          ? 'Extracting study concepts & scripting explainer video...'
          : 'Submitting video & audio job...',
      elapsed_seconds: 0,
    });

    try {
      const res = await fetch('/api/videos/jobs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: cleanPrompt,
          audio_prompt: includeAudio ? audioPrompt.trim() || null : null,
          include_audio: includeAudio,
          aspect_ratio: aspectRatio,
          negative_prompt: negativePrompt.trim() || null,
          audio_negative_prompt: audioNegativePrompt.trim() || null,
          seed: seed.trim() || null,
          selected_files: selectedFiles,
        }),
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Failed to start video job (${res.status})`);
      }

      const data = await res.json();
      setJobId(data.job_id);
      setJobProgress({
        status: data.status,
        progress_percent: data.progress_percent ?? 3,
        stage_label: data.stage_label || 'Queued...',
        elapsed_seconds: data.elapsed_seconds ?? 0,
      });
      pollJobStatus(data.job_id);
    } catch (err) {
      setIsGenerating(false);
      setJobId(null);
      setError(err.message || 'Unable to start video generation.');
    }
  };

  const handleCancelJob = async () => {
    if (!jobId) return;
    try {
      await fetch(`/api/videos/jobs/${jobId}`, { method: 'DELETE' });
    } catch (err) {
      console.error('Cancel video job failed:', err);
    } finally {
      stopPolling();
      setIsGenerating(false);
      setJobId(null);
      setJobProgress((prev) => ({
        ...prev,
        status: 'cancelled',
        stage_label: 'Cancelled',
      }));
    }
  };

  const handleDeleteVideo = async (videoId, e) => {
    if (e) e.stopPropagation();
    try {
      const res = await fetch(`/api/videos/${videoId}`, { method: 'DELETE' });
      if (!res.ok) throw new Error('Failed to delete video');
      setVideos((prev) => {
        const remaining = prev.filter((v) => v.video_id !== videoId);
        if (currentVideo?.video_id === videoId) {
          setCurrentVideo(remaining[0] || null);
        }
        return remaining;
      });
    } catch (err) {
      setError(err.message || 'Could not delete video.');
    }
  };

  const handleCopyPrompt = async (video) => {
    if (!video) return;
    const text = video.audio_prompt && video.audio_prompt !== video.prompt
      ? `Video: ${video.prompt}\nAudio: ${video.audio_prompt}`
      : video.prompt;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(video.video_id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Clipboard fallback ignored if blocked
    }
  };

  const handleReuseSettings = (video) => {
    if (!video) return;
    setPrompt(video.prompt || '');
    setAudioPrompt(video.audio_prompt && video.audio_prompt !== video.prompt ? video.audio_prompt : '');
    setIncludeAudio(Boolean(video.has_audio));
    setAspectRatio(video.aspect_ratio || 'landscape');
    setSeed(video.seed || '');
  };

  const applySample = (sample) => {
    setPrompt(sample.prompt);
    setAudioPrompt(sample.audioPrompt);
    setIncludeAudio(true);
    setError(null);
  };

  return (
    <div className="space-y-6">
      {/* Studio Header Card */}
      <div className="glass-panel rounded-2xl p-5 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div className="p-2.5 rounded-xl bg-burgundy-700/10 border border-burgundy-200 text-burgundy-700 shrink-0">
              <Video className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-xl font-bold text-burgundy-950">Video Studio</h1>
                <span className="px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider bg-burgundy-100 text-burgundy-800 border border-burgundy-200 rounded-full">
                  MP4 + Audio / Spoken Narration
                </span>
              </div>
              <p className="text-xs sm:text-sm text-slate-600 mt-1">
                Turn linked study materials or custom prompts into videos with Google AI Studio (Veo, Gemini &amp; TTS) and open-source fallback rendering.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap self-start sm:self-center">
            {onOpenAiStudio && (
              <button
                type="button"
                onClick={onOpenAiStudio}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                  aiStudioConnected
                    ? 'bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-emerald-100'
                    : 'bg-burgundy-50 text-burgundy-800 border-burgundy-200 hover:bg-burgundy-100'
                }`}
              >
                <KeyRound className="w-3.5 h-3.5" />
                <span>{aiStudioConnected ? 'AI Studio Active' : 'Connect AI Studio'}</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => fetchGallery(false)}
              disabled={isLoadingGallery}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white/80 hover:bg-burgundy-50 text-burgundy-800 border border-burgundy-200 transition disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isLoadingGallery ? 'animate-spin' : ''}`} />
              Refresh ({videos.length})
            </button>
          </div>
        </div>

        {/* Linked Study Materials Selector Bar */}
        <div className="mt-4 p-3.5 glass-well rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <CheckCircle2
              className={`w-4 h-4 shrink-0 ${selectedFiles.length > 0 ? 'text-burgundy-700' : 'text-slate-400'}`}
            />
            {selectedFiles.length > 0 ? (
              <div className="truncate text-slate-700">
                <strong className="text-burgundy-950">
                  Linked to {selectedFiles.length} study file{selectedFiles.length !== 1 ? 's' : ''}:
                </strong>{' '}
                <span className="font-mono text-burgundy-700 font-medium">
                  {activeFilenames.slice(0, 3).join(', ')}
                  {activeFilenames.length > 3 ? ` (+${activeFilenames.length - 3} more)` : ''}
                </span>
              </div>
            ) : (
              <span className="text-slate-500">
                No study files linked yet. Upload lecture slides/PDFs or pick from History ({filesCount}) to generate study explainer videos.
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {onFilesUpload && (
              <label className="cursor-pointer inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-white/80 hover:bg-burgundy-50 text-burgundy-800 border border-burgundy-200 transition">
                <FileUp className="w-3 h-3" />
                <span>{uploading ? 'Uploading...' : 'Upload'}</span>
                <input
                  type="file"
                  multiple
                  accept=".pdf,.pptx,.ppt,.docx,.dat,.md,.txt"
                  onChange={(e) => {
                    if (e.target.files?.length > 0) {
                      onFilesUpload(e.target.files);
                      e.target.value = '';
                    }
                  }}
                  className="hidden"
                  disabled={uploading}
                />
              </label>
            )}
            {onOpenHistory && (
              <button
                type="button"
                onClick={onOpenHistory}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold text-burgundy-700 hover:bg-burgundy-100/70 transition"
              >
                <History className="w-3 h-3" />
                <span>Select Notes</span>
              </button>
            )}
          </div>
        </div>

        {/* Sample Presets */}
        <div className="mt-4 pt-4 border-t border-burgundy-200/70 flex items-center gap-2 flex-wrap">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-burgundy-700/70 mr-1 flex items-center gap-1">
            <Wand2 className="w-3 h-3 text-burgundy-700" /> Presets:
          </span>
          {SAMPLE_VIDEO_PROMPTS.map((sample) => (
            <button
              key={sample.label}
              type="button"
              onClick={() => applySample(sample)}
              disabled={isGenerating}
              className="px-2.5 py-1 rounded-lg text-xs font-medium bg-white/75 hover:bg-burgundy-700 text-burgundy-900 hover:text-white border border-burgundy-200/80 hover:border-burgundy-700 transition disabled:opacity-50"
            >
              {sample.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Two-Column Studio Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Controls Form */}
        <form
          onSubmit={handleGenerate}
          className="lg:col-span-5 glass-panel rounded-2xl p-5 space-y-5 h-fit"
        >
          {/* Visual Prompt */}
          <div>
            <div className="flex items-center justify-between gap-2 mb-2 flex-wrap">
              <label className="block text-xs font-semibold uppercase tracking-wider text-burgundy-900">
                Video Prompt {selectedFiles.length > 0 && <span className="lowercase font-normal text-slate-500">(optional focus)</span>}
              </label>

              {selectedFiles.length > 0 && (
                <button
                  type="button"
                  onClick={handleCraftBriefFromNotes}
                  disabled={craftingScript || isGenerating}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-burgundy-50 hover:bg-burgundy-100 text-burgundy-800 border border-burgundy-200 transition disabled:opacity-50"
                >
                  <BookOpen className={`w-3 h-3 ${craftingScript ? 'animate-pulse' : ''}`} />
                  <span>{craftingScript ? 'Reading Notes...' : 'Craft from Study Notes'}</span>
                </button>
              )}
            </div>
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={
                selectedFiles.length > 0
                  ? 'Describe which topic from your study files to visualize (or leave blank to auto-explain key notes)...'
                  : 'Describe the scene, subject motion, lighting, and camera movement...'
              }
              rows={4}
              disabled={isGenerating}
              className="w-full rounded-xl glass-input px-3.5 py-2.5 text-sm resize-none disabled:opacity-60"
            />
          </div>

          {/* Synchronized AI Audio Section */}
          <div className="rounded-xl glass-well p-3.5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {includeAudio ? (
                  <Volume2 className="w-4 h-4 text-burgundy-700" />
                ) : (
                  <VolumeX className="w-4 h-4 text-slate-400" />
                )}
                <span className="text-xs font-semibold text-burgundy-950">
                  Include Synchronized AI Audio {selectedFiles.length > 0 && aiStudioConnected ? '& TTS Narration' : ''}
                </span>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={includeAudio}
                disabled={isGenerating}
                onClick={() => setIncludeAudio((v) => !v)}
                className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                  includeAudio ? 'bg-burgundy-700' : 'bg-burgundy-200'
                } disabled:opacity-50`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
                    includeAudio ? 'translate-x-4' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            {includeAudio && (
              <div>
                <label className="block text-[11px] font-medium text-slate-600 mb-1.5">
                  Audio / Sound Effects Prompt <span className="text-slate-400">(optional)</span>
                </label>
                <input
                  type="text"
                  value={audioPrompt}
                  onChange={(e) => setAudioPrompt(e.target.value)}
                  placeholder="e.g., Crashing ocean waves, soft wind, calm studio narration..."
                  disabled={isGenerating}
                  className="w-full rounded-lg glass-input px-3 py-2 text-xs"
                />
              </div>
            )}
          </div>

          {/* Aspect Ratio */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-burgundy-900 mb-2">
              Aspect Ratio
            </label>
            <div className="grid grid-cols-3 gap-2">
              {ASPECT_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  disabled={isGenerating}
                  onClick={() => setAspectRatio(opt.value)}
                  className={`p-2 rounded-xl border text-left transition ${
                    aspectRatio === opt.value
                      ? 'bg-burgundy-700 border-burgundy-700 text-white shadow-sm shadow-burgundy-800/20'
                      : 'bg-white/65 border-burgundy-200 text-burgundy-900 hover:bg-burgundy-50/80'
                  } disabled:opacity-50`}
                >
                  <div className="text-xs font-semibold">{opt.label.split(' ')[0]}</div>
                  <div
                    className={`text-[10px] font-mono mt-0.5 ${
                      aspectRatio === opt.value ? 'text-burgundy-100' : 'text-slate-500'
                    }`}
                  >
                    {opt.dims}
                  </div>
                </button>
              ))}
            </div>
          </div>

          {/* Advanced Controls Accordion */}
          <div className="border border-burgundy-200/80 rounded-xl overflow-hidden bg-white/55 backdrop-blur-sm">
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-semibold text-burgundy-900 hover:bg-burgundy-50/60 transition"
            >
              <span className="flex items-center gap-2">
                <SlidersHorizontal className="w-3.5 h-3.5 text-burgundy-700" />
                Advanced Options (Negative Prompts &amp; Seed)
              </span>
              {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {showAdvanced && (
              <div className="p-3.5 pt-2 space-y-3 border-t border-burgundy-200/70">
                <div>
                  <label className="block text-[11px] font-medium text-slate-600 mb-1">
                    Visual Negative Prompt
                  </label>
                  <input
                    type="text"
                    value={negativePrompt}
                    onChange={(e) => setNegativePrompt(e.target.value)}
                    placeholder="blurry, distorted, static, watermark..."
                    disabled={isGenerating}
                    className="w-full rounded-lg glass-input px-3 py-1.5 text-xs"
                  />
                </div>
                {includeAudio && (
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">
                      Audio Negative Prompt
                    </label>
                    <input
                      type="text"
                      value={audioNegativePrompt}
                      onChange={(e) => setAudioNegativePrompt(e.target.value)}
                      placeholder="harsh clipping, distortion, silence..."
                      disabled={isGenerating}
                      className="w-full rounded-lg glass-input px-3 py-1.5 text-xs"
                    />
                  </div>
                )}
                <div>
                  <label className="block text-[11px] font-medium text-slate-600 mb-1">
                    Seed (optional integer)
                  </label>
                  <input
                    type="text"
                    value={seed}
                    onChange={(e) => setSeed(e.target.value)}
                    placeholder="Leave blank for random seed"
                    disabled={isGenerating}
                    className="w-full rounded-lg glass-input px-3 py-1.5 text-xs font-mono"
                  />
                </div>
              </div>
            )}
          </div>

          {/* Submit / Progress Bar */}
          {!isGenerating ? (
            <button
              type="submit"
              disabled={!prompt.trim() && selectedFiles.length === 0}
              className="w-full py-3 px-4 rounded-xl bg-gradient-to-r from-burgundy-700 to-burgundy-800 hover:from-burgundy-600 hover:to-burgundy-700 text-white font-semibold text-sm shadow-lg shadow-burgundy-900/20 flex items-center justify-center gap-2 transition disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Sparkles className="w-4 h-4" />
              {selectedFiles.length > 0 && !prompt.trim()
                ? includeAudio
                  ? 'Generate Study Explainer Video + Audio'
                  : 'Generate Silent Study Video'
                : includeAudio
                ? 'Generate Video + Audio'
                : 'Generate Silent Video'}
            </button>
          ) : (
            <div className="p-4 rounded-xl bg-white/80 backdrop-blur-md border border-burgundy-300 space-y-3 shadow-sm">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-semibold text-burgundy-800 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5 animate-pulse text-burgundy-700" />
                  {jobProgress.status === 'synthesizing_audio'
                    ? 'Synthesizing Audio...'
                    : jobProgress.status === 'finalizing'
                    ? 'Finalizing MP4...'
                    : 'Rendering Video...'}
                </span>
                <span className="font-mono font-bold text-burgundy-900">
                  {jobProgress.progress_percent}% &middot; {jobProgress.elapsed_seconds.toFixed(1)}s
                </span>
              </div>

              <div className="w-full h-2.5 rounded-full bg-burgundy-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-burgundy-700 via-burgundy-500 to-rose-400 transition-all duration-300"
                  style={{ width: `${Math.max(4, jobProgress.progress_percent)}%` }}
                />
              </div>

              <div className="flex items-center justify-between gap-2">
                <p className="text-[11px] text-slate-600 truncate">{jobProgress.stage_label}</p>
                <button
                  type="button"
                  onClick={handleCancelJob}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-medium bg-burgundy-50 hover:bg-burgundy-100 text-burgundy-800 border border-burgundy-200 transition shrink-0"
                >
                  <XCircle className="w-3 h-3" />
                  Cancel
                </button>
              </div>
            </div>
          )}

          {error && (
            <div className="p-3 rounded-xl bg-rose-50/95 border border-rose-300 text-rose-900 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}
        </form>

        {/* Right: Active Video Player Stage */}
        <div className="lg:col-span-7 glass-panel rounded-2xl p-5 flex flex-col justify-between min-h-[420px]">
          {currentVideo ? (
            <div className="space-y-4">
              <div className="relative rounded-xl overflow-hidden bg-burgundy-950 border border-burgundy-200/80 flex items-center justify-center max-h-[480px] shadow-md">
                <video
                  key={currentVideo.video_url}
                  src={currentVideo.video_url}
                  controls
                  playsInline
                  autoPlay
                  loop
                  className="w-full max-h-[480px] object-contain"
                />
              </div>

              {/* Metadata & Action Bar */}
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-3 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                        currentVideo.has_audio
                          ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                          : 'bg-burgundy-50 text-burgundy-800 border-burgundy-200'
                      }`}
                    >
                      {currentVideo.has_audio ? (
                        <>
                          <Volume2 className="w-3 h-3" /> Audio Included
                        </>
                      ) : (
                        <>
                          <VolumeX className="w-3 h-3" /> Silent Clip
                        </>
                      )}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-white/80 border border-burgundy-200/80 text-burgundy-900 text-[11px] font-mono">
                      {currentVideo.width}×{currentVideo.height} &middot; {currentVideo.duration_seconds}s
                    </span>
                    <span className="px-2 py-0.5 rounded bg-burgundy-50 border border-burgundy-200 text-burgundy-800 text-[11px] font-mono">
                      {currentVideo.video_model}
                      {currentVideo.audio_model ? ` + ${currentVideo.audio_model}` : ''}
                    </span>
                    {currentVideo.source_files?.length > 0 && (
                      <span className="px-2.5 py-0.5 rounded-full bg-burgundy-50 border border-burgundy-200 text-burgundy-800 text-[11px] font-semibold">
                        Study Linked: {currentVideo.source_files.join(', ')}
                      </span>
                    )}
                    <span className="px-2 py-0.5 rounded bg-white/80 border border-burgundy-200/70 text-slate-600 text-[11px] font-mono">
                      {currentVideo.generation_seconds}s build
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleReuseSettings(currentVideo)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-white/80 hover:bg-burgundy-50 text-burgundy-900 border border-burgundy-200 transition"
                    >
                      <Maximize2 className="w-3.5 h-3.5" />
                      Reuse
                    </button>
                    <button
                      type="button"
                      onClick={() => handleCopyPrompt(currentVideo)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-white/80 hover:bg-burgundy-50 text-burgundy-900 border border-burgundy-200 transition"
                    >
                      {copiedId === currentVideo.video_id ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-600" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          Copy
                        </>
                      )}
                    </button>
                    <a
                      href={currentVideo.video_url}
                      download={currentVideo.filename}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-burgundy-700 hover:bg-burgundy-800 text-white shadow-sm transition"
                    >
                      <Download className="w-3.5 h-3.5" />
                      MP4
                    </a>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteVideo(currentVideo.video_id, e)}
                      className="p-1.5 rounded-lg bg-white/80 hover:bg-rose-50 text-slate-500 hover:text-rose-700 border border-burgundy-200 hover:border-rose-300 transition"
                      title="Delete video"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div className="p-3 rounded-xl glass-well text-xs text-slate-700 space-y-1.5">
                  {currentVideo.grounded_topic && (
                    <p className="font-bold text-burgundy-700">Topic: {currentVideo.grounded_topic}</p>
                  )}
                  <p>
                    <span className="font-semibold text-burgundy-900">Video Prompt:</span> {currentVideo.prompt}
                  </p>
                  {currentVideo.narration_script && (
                    <p>
                      <span className="font-semibold text-burgundy-800">Narration Script:</span>{' '}
                      &ldquo;{currentVideo.narration_script}&rdquo;
                    </p>
                  )}
                  {currentVideo.audio_prompt && (
                    <p>
                      <span className="font-semibold text-emerald-700">Audio Prompt:</span>{' '}
                      {currentVideo.audio_prompt}
                    </p>
                  )}
                  {currentVideo.note && (
                    <p className="text-amber-800 bg-amber-50/80 border border-amber-200/80 rounded-lg px-2.5 py-1.5 text-[11px] mt-1">
                      Note: {currentVideo.note}
                    </p>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-8 border-2 border-dashed border-burgundy-200 rounded-xl bg-white/45">
              <div className="p-4 rounded-2xl bg-burgundy-700/10 border border-burgundy-200 text-burgundy-700 mb-3">
                <Film className="w-8 h-8" />
              </div>
              <h3 className="text-sm font-semibold text-burgundy-950">No Video Selected Yet</h3>
              <p className="text-xs text-slate-600 max-w-sm mt-1">
                Link study notes above (or enter any visual &amp; sound prompt) and click{' '}
                <span className="text-burgundy-700 font-semibold">Generate</span>.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Saved Video History Gallery */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-bold text-burgundy-950 flex items-center gap-2">
            <Film className="w-4 h-4 text-burgundy-700" />
            Generated Video Gallery ({videos.length})
          </h2>
        </div>

        {videos.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-500">
            Generated MP4 videos will appear here and persist across reloads.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {videos.map((vid) => {
              const isSelected = currentVideo?.video_id === vid.video_id;
              return (
                <div
                  key={vid.video_id}
                  onClick={() => setCurrentVideo(vid)}
                  className={`group cursor-pointer rounded-xl overflow-hidden border transition bg-white/75 backdrop-blur-md ${
                    isSelected
                      ? 'border-burgundy-700 ring-2 ring-burgundy-700/25 shadow-md'
                      : 'border-burgundy-200/80 hover:border-burgundy-400'
                  }`}
                >
                  <div className="relative aspect-video bg-burgundy-950 overflow-hidden">
                    <video
                      src={vid.video_url}
                      muted
                      preload="metadata"
                      playsInline
                      className="w-full h-full object-cover"
                      onMouseEnter={(e) => e.currentTarget.play().catch(() => {})}
                      onMouseLeave={(e) => {
                        e.currentTarget.pause();
                        e.currentTarget.currentTime = 0;
                      }}
                    />
                    <div className="absolute top-2 left-2 flex items-center gap-1.5">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold backdrop-blur ${
                          vid.has_audio
                            ? 'bg-emerald-600/90 text-white'
                            : 'bg-burgundy-950/80 text-white'
                        }`}
                      >
                        {vid.has_audio ? <Volume2 className="w-2.5 h-2.5" /> : <VolumeX className="w-2.5 h-2.5" />}
                        {vid.has_audio ? 'Audio' : 'Silent'}
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-burgundy-950/80 text-white text-[10px] font-mono">
                        {vid.duration_seconds}s
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteVideo(vid.video_id, e)}
                      className="absolute top-2 right-2 p-1.5 rounded-lg bg-white/90 hover:bg-burgundy-700 text-burgundy-900 hover:text-white opacity-0 group-hover:opacity-100 transition"
                      title="Delete video"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <div className="p-3 space-y-1">
                    <p className="text-xs text-burgundy-950 line-clamp-2 font-medium">
                      {vid.grounded_topic || vid.prompt}
                    </p>
                    <div className="flex items-center justify-between text-[10px] text-slate-500 font-mono">
                      <span className="truncate max-w-[160px]">{vid.video_model}</span>
                      <span>
                        {vid.source_files?.length > 0 ? vid.source_files[0] : `${vid.width}×${vid.height}`}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
