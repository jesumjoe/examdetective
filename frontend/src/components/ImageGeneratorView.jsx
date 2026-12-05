import React, { useState, useEffect, useRef } from 'react';
import {
  BookOpen,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  FileUp,
  History,
  Image as ImageIcon,
  KeyRound,
  Layers,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Wand2,
  XCircle,
} from 'lucide-react';

const STYLE_OPTIONS = [
  { id: 'natural', label: 'Natural (Any Prompt)', desc: 'Follows your prompt directly with no forced style' },
  { id: 'photorealistic', label: 'Photorealistic', desc: 'Sharp camera lighting & realistic detail' },
  { id: 'illustration', label: 'Illustration / Art', desc: 'Vibrant digital artwork & concept style' },
  { id: 'diagram', label: 'Study Diagram', desc: 'Clean isometric schematic & educational figure' },
  { id: 'anime', label: 'Anime / Stylized', desc: 'Cel-shaded anime illustration style' },
];

const ASPECT_OPTIONS = [
  { id: 'square', label: 'Square (1:1)', dims: '1024 × 1024' },
  { id: 'landscape', label: 'Landscape (3:2)', dims: '1152 × 768' },
  { id: 'portrait', label: 'Portrait (2:3)', dims: '768 × 1152' },
];

const SAMPLE_PROMPTS = [
  'Create a labeled architecture diagram explaining the core mechanism in these study notes',
  'Clean isometric visual diagram illustrating how components communicate in the system',
  'Futuristic floating glass library above the clouds at golden sunset',
  'Macro photograph of raindrops on a neon-lit cybernetic leaf, shallow depth of field',
];

/**
 * Study-material-linked & any-prompt Image Studio powered by Google AI Studio
 * (Gemini Image) with automatic fallback to FLUX.1 / SD 3.5 / AI Horde.
 */
export default function ImageGeneratorView({
  filesCount = 0,
  selectedFiles = [],
  uploading = false,
  onFilesUpload,
  onOpenHistory,
  aiStudioConnected = false,
  onOpenAiStudio,
}) {
  const [prompt, setPrompt] = useState('');
  const [style, setStyle] = useState(selectedFiles.length > 0 ? 'diagram' : 'natural');
  const [aspectRatio, setAspectRatio] = useState('square');
  const [negativePrompt, setNegativePrompt] = useState('');
  const [steps, setSteps] = useState(22);
  const [seed, setSeed] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [craftingPrompt, setCraftingPrompt] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [jobStatus, setJobStatus] = useState(null);
  const [error, setError] = useState('');
  const [activeImage, setActiveImage] = useState(null);
  const [gallery, setGallery] = useState([]);
  const [copiedPrompt, setCopiedPrompt] = useState(false);
  const pollTimerRef = useRef(null);

  const activeFilenames = selectedFiles.map((p) => p.split(/[\\/]/).pop());

  useEffect(() => {
    fetchGallery();
    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
  }, []);

  const stopPolling = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  const fetchGallery = async () => {
    try {
      const res = await fetch('/api/images');
      if (!res.ok) return;
      const data = await res.json();
      if (data.images) {
        setGallery(data.images);
        if (!activeImage && data.images.length > 0) {
          setActiveImage(data.images[0]);
        }
      }
    } catch (e) {
      console.error('Failed to load image gallery', e);
    }
  };

  const handleCraftPromptFromNotes = async () => {
    if (selectedFiles.length === 0 || craftingPrompt || generating) return;
    setError('');
    setCraftingPrompt(true);
    try {
      const res = await fetch('/api/study/ground-prompt', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode: 'image',
          prompt: prompt.trim(),
          selected_files: selectedFiles,
          style,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Could not extract visual concept from study files.');
      }
      if (data.prompt) {
        setPrompt(data.prompt);
      }
    } catch (err) {
      setError(err.message || 'Failed to craft study prompt.');
    } finally {
      setCraftingPrompt(false);
    }
  };

  const handleGenerate = async (e) => {
    if (e) e.preventDefault();
    if (!prompt.trim() && selectedFiles.length === 0) {
      setError('Enter an image prompt or select study material files from History.');
      return;
    }

    stopPolling();
    setError('');
    setGenerating(true);
    setJobStatus({
      status: 'queued',
      progress_percent: 4,
      stage_label:
        selectedFiles.length > 0
          ? 'Reading linked study notes & crafting concept prompt...'
          : 'Submitting prompt to image studio workers...',
      elapsed_seconds: 0,
    });

    try {
      const res = await fetch('/api/images/jobs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: prompt.trim(),
          style,
          aspect_ratio: aspectRatio,
          negative_prompt: negativePrompt.trim() || null,
          steps: Number(steps) || 22,
          seed: seed.trim() || null,
          selected_files: selectedFiles,
        }),
      });

      const initialJob = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(initialJob.detail || `Failed to start generation (${res.status})`);
      }

      setJobStatus(initialJob);
      const jobId = initialJob.job_id;

      pollTimerRef.current = setInterval(async () => {
        try {
          const pollRes = await fetch(`/api/images/jobs/${encodeURIComponent(jobId)}`);
          const statusData = await pollRes.json().catch(() => ({}));
          if (!pollRes.ok) {
            throw new Error(statusData.detail || 'Lost connection to generation job.');
          }

          setJobStatus(statusData);

          if (statusData.status === 'completed' && statusData.result) {
            stopPolling();
            setGenerating(false);
            const rec = statusData.result;
            setActiveImage(rec);
            setGallery((prev) => [rec, ...prev.filter((img) => img.image_id !== rec.image_id)]);
            setTimeout(() => setJobStatus(null), 2400);
          } else if (statusData.status === 'failed' || statusData.status === 'cancelled') {
            stopPolling();
            setGenerating(false);
            if (statusData.status === 'failed') {
              setError(statusData.error || 'Image generation failed. Please try again.');
            }
          }
        } catch (pollErr) {
          stopPolling();
          setGenerating(false);
          setError(pollErr.message || 'Failed while tracking generation progress.');
        }
      }, 450);
    } catch (err) {
      stopPolling();
      setGenerating(false);
      setJobStatus(null);
      setError(err.message || 'Image generation failed. Please try again.');
    }
  };

  const handleCancelJob = async () => {
    const jobId = jobStatus?.job_id;
    stopPolling();
    setGenerating(false);
    setJobStatus(null);
    if (jobId) {
      try {
        await fetch(`/api/images/jobs/${encodeURIComponent(jobId)}`, { method: 'DELETE' });
      } catch (e) {
        console.error('Cancel failed', e);
      }
    }
  };

  const handleDelete = async (imageId, e) => {
    e.stopPropagation();
    try {
      const res = await fetch(`/api/images/${encodeURIComponent(imageId)}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        setGallery((prev) => {
          const next = prev.filter((img) => img.image_id !== imageId);
          if (activeImage?.image_id === imageId) {
            setActiveImage(next[0] || null);
          }
          return next;
        });
      }
    } catch (err) {
      console.error('Failed to delete image', err);
    }
  };

  const handleCopyPrompt = (txt) => {
    navigator.clipboard.writeText(txt);
    setCopiedPrompt(true);
    setTimeout(() => setCopiedPrompt(false), 1800);
  };

  const handleRemix = (img) => {
    setPrompt(img.prompt || '');
    if (STYLE_OPTIONS.some((s) => s.id === img.style)) setStyle(img.style);
    if (ASPECT_OPTIONS.some((a) => a.id === img.aspect_ratio)) setAspectRatio(img.aspect_ratio);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="space-y-8">
      {/* Prompt & Configuration Card */}
      <section className="glass-panel rounded-2xl p-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-burgundy-200/70">
          <div>
            <h2 className="text-base font-bold text-burgundy-950 flex items-center gap-2">
              <ImageIcon className="w-4 h-4 text-burgundy-700" />
              <span>AI Image Studio</span>
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Generate study diagrams, visual explanations, or custom scenes linked directly to your uploaded notes.
            </p>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {onOpenAiStudio && (
              <button
                type="button"
                onClick={onOpenAiStudio}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition ${
                  aiStudioConnected
                    ? 'bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-emerald-100'
                    : 'bg-burgundy-50 text-burgundy-800 border-burgundy-200 hover:bg-burgundy-100'
                }`}
              >
                <KeyRound className="w-3 h-3" />
                <span>{aiStudioConnected ? 'Google AI Studio Active' : 'Connect Google AI Studio'}</span>
              </button>
            )}

            {onOpenHistory && (
              <button
                type="button"
                onClick={onOpenHistory}
                className="text-xs text-burgundy-800 hover:bg-burgundy-50 font-medium inline-flex items-center gap-1 bg-white/80 px-2.5 py-1 rounded-lg border border-burgundy-200 transition"
              >
                <History className="w-3.5 h-3.5 text-burgundy-700" />
                <span>Study Files ({filesCount})</span>
              </button>
            )}
          </div>
        </div>

        {/* Linked Study Material Selector Bar */}
        <div className="p-3.5 glass-well rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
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
                No study files linked yet. Upload lecture notes or pick from History to ground visuals in your coursework.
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
                className="px-2.5 py-1 rounded-lg text-[11px] font-semibold text-burgundy-700 hover:bg-burgundy-100/70 transition"
              >
                Select Notes
              </button>
            )}
          </div>
        </div>

        <form onSubmit={handleGenerate} className="space-y-5">
          {/* Prompt Box */}
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <label className="block text-xs font-semibold uppercase tracking-wider text-burgundy-900">
                Image Prompt {selectedFiles.length > 0 && <span className="lowercase font-normal text-slate-500">(optional topic focus — or leave blank to auto-illustrate notes)</span>}
              </label>

              {selectedFiles.length > 0 && (
                <button
                  type="button"
                  onClick={handleCraftPromptFromNotes}
                  disabled={craftingPrompt || generating}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-burgundy-50 hover:bg-burgundy-100 text-burgundy-800 border border-burgundy-200 transition disabled:opacity-50"
                >
                  <BookOpen className={`w-3 h-3 ${craftingPrompt ? 'animate-pulse' : ''}`} />
                  <span>{craftingPrompt ? 'Reading Study Notes...' : 'Craft Prompt from Study Notes'}</span>
                </button>
              )}
            </div>

            <textarea
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={
                selectedFiles.length > 0
                  ? 'Describe which concept/topic from your linked notes to illustrate (or leave blank to generate automatically from your notes)...'
                  : 'Describe anything you want to generate...'
              }
              className="w-full glass-input rounded-xl px-4 py-3 text-sm resize-y leading-relaxed"
            />

            {/* Quick Sample Prompt Pills */}
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span className="text-[11px] font-semibold text-burgundy-700/70 mr-1">Try:</span>
              {SAMPLE_PROMPTS.map((sample, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setPrompt(sample)}
                  className="text-[11px] text-burgundy-900 hover:text-white bg-white/75 hover:bg-burgundy-700 px-2.5 py-1 rounded-lg border border-burgundy-200/80 hover:border-burgundy-700 transition truncate max-w-[260px]"
                  title={sample}
                >
                  {sample}
                </button>
              ))}
            </div>
          </div>

          {/* Style Presets */}
          <div className="space-y-2">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-burgundy-900 flex items-center gap-1.5">
              <Wand2 className="w-3.5 h-3.5 text-burgundy-700" />
              <span>Style Preset</span>
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {STYLE_OPTIONS.map((opt) => {
                const isSelected = style === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setStyle(opt.id)}
                    className={`p-2.5 rounded-xl border text-left transition ${
                      isSelected
                        ? 'bg-burgundy-700 border-burgundy-700 text-white shadow-sm shadow-burgundy-800/20'
                        : 'bg-white/60 border-burgundy-200 text-burgundy-900 hover:border-burgundy-400 hover:bg-burgundy-50/75'
                    }`}
                  >
                    <div className="text-xs font-bold truncate">{opt.label}</div>
                    <div
                      className={`text-[10px] mt-0.5 line-clamp-2 leading-snug ${
                        isSelected ? 'text-burgundy-100' : 'text-slate-500'
                      }`}
                    >
                      {opt.desc}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Aspect Ratio + Advanced Toggle */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2 border-t border-burgundy-200/70">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-semibold text-burgundy-900 mr-1">Aspect Ratio:</span>
              {ASPECT_OPTIONS.map((ar) => (
                <button
                  key={ar.id}
                  type="button"
                  onClick={() => setAspectRatio(ar.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                    aspectRatio === ar.id
                      ? 'bg-burgundy-700 border-burgundy-700 text-white shadow-sm'
                      : 'bg-white/65 border-burgundy-200 text-burgundy-900 hover:bg-burgundy-50/80'
                  }`}
                >
                  {ar.label} <span className="text-[10px] opacity-80 font-mono">({ar.dims})</span>
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="text-xs font-medium text-burgundy-700 hover:text-burgundy-900 flex items-center gap-1.5 self-start sm:self-auto"
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>{showAdvanced ? 'Hide Advanced' : 'Advanced Options'}</span>
            </button>
          </div>

          {/* Collapsible Advanced Options */}
          {showAdvanced && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-4 rounded-xl glass-well">
              <div className="sm:col-span-2">
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Negative Prompt (what to avoid)
                </label>
                <input
                  type="text"
                  value={negativePrompt}
                  onChange={(e) => setNegativePrompt(e.target.value)}
                  placeholder="blurry, watermark, distorted hands, low quality..."
                  className="w-full glass-input rounded-lg px-3 py-1.5 text-xs"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                    Steps ({steps})
                  </label>
                  <input
                    type="range"
                    min={14}
                    max={30}
                    value={steps}
                    onChange={(e) => setSteps(Number(e.target.value))}
                    className="w-full accent-burgundy-700 mt-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                    Seed (optional)
                  </label>
                  <input
                    type="text"
                    value={seed}
                    onChange={(e) => setSeed(e.target.value)}
                    placeholder="Random"
                    className="w-full glass-input rounded-lg px-2.5 py-1.5 text-xs font-mono"
                  />
                </div>
              </div>
            </div>
          )}

          {error && (
            <div className="p-3 rounded-xl bg-rose-50/95 border border-rose-300 text-xs text-rose-900">
              {error}
            </div>
          )}

          {/* Live Progress Bar Panel */}
          {jobStatus && (
            <div className="p-4 rounded-xl bg-white/80 backdrop-blur-md border border-burgundy-300 space-y-3 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold uppercase ${
                      jobStatus.status === 'completed'
                        ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                        : 'bg-burgundy-100 text-burgundy-800 border border-burgundy-200'
                    }`}
                  >
                    {jobStatus.status}
                  </span>
                  <span className="font-medium text-burgundy-950">{jobStatus.stage_label}</span>
                </div>

                <div className="flex items-center gap-3 font-mono">
                  <span className="text-slate-600 flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    {Number(jobStatus.elapsed_seconds || 0).toFixed(1)}s
                  </span>
                  <span className="font-bold text-burgundy-700 text-sm">
                    {jobStatus.progress_percent}%
                  </span>
                </div>
              </div>

              {/* Animated Progress Track */}
              <div className="w-full h-2.5 bg-burgundy-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ease-out ${
                    jobStatus.status === 'completed'
                      ? 'bg-emerald-600'
                      : 'bg-gradient-to-r from-burgundy-700 via-burgundy-500 to-rose-400 animate-pulse'
                  }`}
                  style={{ width: `${Math.max(4, Math.min(100, jobStatus.progress_percent || 0))}%` }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600 font-mono">
                <div className="flex flex-wrap items-center gap-3">
                  {jobStatus.queue_position !== null && jobStatus.queue_position !== undefined && (
                    <span>Queue Position: #{jobStatus.queue_position}</span>
                  )}
                  {jobStatus.wait_time_seconds !== null && jobStatus.wait_time_seconds !== undefined && jobStatus.status !== 'completed' && (
                    <span>Est. Remaining: ~{jobStatus.wait_time_seconds}s</span>
                  )}
                  {jobStatus.eligible_workers !== null && jobStatus.eligible_workers !== undefined && (
                    <span>GPU Workers: {jobStatus.eligible_workers}</span>
                  )}
                </div>

                {generating && (
                  <button
                    type="button"
                    onClick={handleCancelJob}
                    className="inline-flex items-center gap-1 text-burgundy-700 hover:text-burgundy-900 font-sans font-semibold transition"
                  >
                    <XCircle className="w-3.5 h-3.5" />
                    <span>Cancel</span>
                  </button>
                )}
              </div>
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={generating || (!prompt.trim() && selectedFiles.length === 0)}
              className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-gradient-to-r from-burgundy-700 to-burgundy-800 hover:from-burgundy-600 hover:to-burgundy-700 text-white text-xs font-bold rounded-xl shadow-lg shadow-burgundy-900/20 transition-all transform hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {generating ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  <span>Generating ({jobStatus?.progress_percent ?? 0}%)...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>
                    {selectedFiles.length > 0 && !prompt.trim()
                      ? 'Generate Study Visual'
                      : 'Generate Image'}
                  </span>
                </>
              )}
            </button>
          </div>
        </form>
      </section>

      {/* Active Image Preview */}
      {activeImage && (
        <section className="glass-panel rounded-2xl p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-burgundy-200/70">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-burgundy-100 text-burgundy-800 border border-burgundy-200">
                {activeImage.image_id}
              </span>
              <span className="text-xs text-slate-600 font-mono">
                {activeImage.width}×{activeImage.height} • {activeImage.model_used} ({activeImage.provider}) • {activeImage.generation_seconds}s
              </span>
              {activeImage.source_files?.length > 0 && (
                <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-burgundy-50 text-burgundy-800 border border-burgundy-200">
                  Study Linked: {activeImage.source_files.join(', ')}
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => handleCopyPrompt(activeImage.prompt)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white/80 hover:bg-burgundy-50 text-xs text-burgundy-900 border border-burgundy-200 rounded-lg transition"
              >
                {copiedPrompt ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedPrompt ? 'Copied' : 'Copy Prompt'}</span>
              </button>

              <button
                onClick={() => handleRemix(activeImage)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white/80 hover:bg-burgundy-50 text-xs text-burgundy-900 border border-burgundy-200 rounded-lg transition"
              >
                <Wand2 className="w-3.5 h-3.5 text-burgundy-700" />
                <span>Reuse Prompt</span>
              </button>

              <a
                href={activeImage.image_url}
                download={activeImage.filename}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 bg-burgundy-700 hover:bg-burgundy-800 text-xs text-white font-semibold rounded-lg shadow transition"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download</span>
              </a>
            </div>
          </div>

          <div className="flex justify-center glass-well rounded-xl p-4">
            <img
              src={activeImage.image_url}
              alt={activeImage.prompt}
              className="max-h-[540px] w-auto rounded-lg shadow-xl object-contain"
            />
          </div>

          <div className="p-3.5 rounded-xl glass-well text-xs space-y-1">
            {activeImage.grounded_topic && (
              <div className="text-[11px] font-bold text-burgundy-700">
                Topic: {activeImage.grounded_topic}
              </div>
            )}
            <div className="text-[11px] font-semibold text-burgundy-800 uppercase tracking-wider">
              Prompt ({activeImage.style})
            </div>
            <p className="text-slate-800 leading-relaxed">{activeImage.prompt}</p>
            {activeImage.seed && (
              <div className="text-[11px] font-mono text-slate-500 pt-1">
                Seed: {activeImage.seed} • {activeImage.created_at}
              </div>
            )}
          </div>
        </section>
      )}

      {/* Persistent Image Gallery */}
      {gallery.length > 0 && (
        <section className="glass-panel rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-burgundy-950 flex items-center gap-2">
              <Layers className="w-4 h-4 text-burgundy-700" />
              <span>Generated Image History ({gallery.length})</span>
            </h3>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
            {gallery.map((img) => {
              const isSelected = activeImage?.image_id === img.image_id;
              return (
                <div
                  key={img.image_id}
                  onClick={() => setActiveImage(img)}
                  className={`group relative cursor-pointer rounded-xl overflow-hidden border transition bg-white/75 backdrop-blur-md ${
                    isSelected
                      ? 'border-burgundy-700 ring-2 ring-burgundy-700/25 shadow-md'
                      : 'border-burgundy-200/80 hover:border-burgundy-400'
                  }`}
                >
                  <img
                    src={img.image_url}
                    alt={img.prompt}
                    className="w-full h-36 object-cover"
                    loading="lazy"
                  />
                  <div className="p-2.5 space-y-1">
                    <p className="text-[11px] text-burgundy-950 font-medium line-clamp-2 leading-snug">
                      {img.grounded_topic || img.prompt}
                    </p>
                    <div className="text-[10px] font-mono text-slate-500 flex items-center justify-between gap-1">
                      <span>{img.width}×{img.height}</span>
                      {img.source_files?.length > 0 && (
                        <span className="truncate max-w-[90px] text-burgundy-700">{img.source_files[0]}</span>
                      )}
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDelete(img.image_id, e)}
                    title="Delete image"
                    className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 p-1.5 rounded-lg bg-white/90 text-burgundy-900 hover:bg-burgundy-700 hover:text-white border border-burgundy-200 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
