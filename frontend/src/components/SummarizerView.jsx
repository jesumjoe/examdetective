import React, { useState } from 'react';
import {
  AlignLeft,
  AlignJustify,
  BookOpen,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  FileUp,
  History,
  Layers,
  ListChecks,
  Printer,
  SlidersHorizontal,
  Sparkles,
  Tag,
  Zap,
} from 'lucide-react';

/**
 * Multi-file Summarizer workspace allowing students to compile multiple
 * study documents and choose between Brief, Detailed, or Ultra (unlimited) depth.
 */
export default function SummarizerView({
  filesCount,
  selectedFiles,
  uploading,
  dragOver,
  setDragOver,
  onFilesUpload,
  onOpenHistory,
  detailLevel,
  setDetailLevel,
  customFocus,
  setCustomFocus,
  loading,
  summary,
  onGenerateSummary,
}) {
  const [copied, setCopied] = useState(false);
  const activeFilenames = selectedFiles.map((p) => p.split(/[\\/]/).pop());

  const buildMarkdown = () => {
    if (!summary) return '';
    let md = `# ${summary.title}\n`;
    md += `**Detail Level:** ${summary.detail_level.toUpperCase()} | **Files Compiled:** ${summary.source_files.length} | **Words Analyzed:** ${summary.total_word_count.toLocaleString()}\n`;
    if (summary.custom_focus) {
      md += `**Focus:** ${summary.custom_focus}\n`;
    }
    md += `\n## Executive Overview\n${summary.executive_overview}\n\n`;

    if (summary.key_takeaways?.length > 0) {
      md += `## Key Takeaways\n`;
      summary.key_takeaways.forEach((pt) => {
        md += `- ${pt}\n`;
      });
      md += `\n`;
    }

    if (summary.sections?.length > 0) {
      md += `## Compiled Document Breakdown\n\n`;
      summary.sections.forEach((sec) => {
        md += `### ${sec.title}\n${sec.summary}\n`;
        sec.bullet_points?.forEach((bp) => {
          md += `- ${bp}\n`;
        });
        md += `\n`;
      });
    }

    if (summary.key_concepts?.length > 0) {
      md += `## Key Concepts & Definitions\n`;
      summary.key_concepts.forEach((kc) => {
        md += `- **${kc.term}** *(${kc.source_file})*: ${kc.definition}\n`;
      });
      md += `\n`;
    }

    if (summary.top_themes?.length > 0) {
      md += `**Top Themes:** ${summary.top_themes.join(', ')}\n`;
    }
    return md;
  };

  const handleCopyMarkdown = () => {
    const md = buildMarkdown();
    if (!md) return;
    navigator.clipboard.writeText(md);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadMarkdown = () => {
    const md = buildMarkdown();
    if (!md) return;
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${summary.summary_id}_${summary.detail_level}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-8">
      {/* Input & Preferences Card */}
      <section className="glass-panel rounded-2xl p-6 space-y-6 no-print">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-burgundy-200/70">
          <div>
            <h2 className="text-base font-bold text-burgundy-950 flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-burgundy-700" />
              <span>Multi-File AI Summarizer</span>
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Upload multiple slides, notes, or handouts and compile them into a unified Brief, Detailed, or Ultra summary.
            </p>
          </div>

          <button
            onClick={onOpenHistory}
            className="text-xs text-burgundy-800 hover:bg-burgundy-50 font-medium flex items-center gap-1 self-start sm:self-auto bg-white/80 px-2.5 py-1.5 rounded-lg border border-burgundy-200 transition"
          >
            <History className="w-3.5 h-3.5 text-burgundy-700" />
            <span>Check History ({filesCount})</span>
          </button>
        </div>

        {/* Multi-file Drag & Drop Upload Zone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            if (e.dataTransfer.files?.length > 0) {
              onFilesUpload(e.dataTransfer.files);
            }
          }}
          className={`border-2 border-dashed rounded-xl p-8 text-center transition cursor-pointer backdrop-blur-sm ${
            dragOver
              ? 'border-burgundy-700 bg-burgundy-100/60'
              : 'border-burgundy-300/80 hover:border-burgundy-500 bg-white/45'
          }`}
        >
          <label className="cursor-pointer flex flex-col items-center space-y-2">
            <div className="p-3 bg-burgundy-100/80 border border-burgundy-200 rounded-full text-burgundy-700">
              <FileUp className="w-6 h-6" />
            </div>
            <div className="text-xs text-burgundy-950 font-semibold">
              {uploading
                ? 'Uploading & indexing documents...'
                : 'Drop multiple lecture files here, or click to select files'}
            </div>
            <p className="text-[11px] text-slate-500">
              Multi-file upload supported • .pdf, .pptx, .docx, .dat, .md, and .txt
            </p>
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
        </div>

        {/* Compact Active Files Status Bar */}
        <div className="flex items-center justify-between p-3.5 glass-well rounded-xl text-xs">
          <div className="flex items-center gap-2 overflow-hidden">
            <CheckCircle2
              className={`w-4 h-4 shrink-0 ${
                selectedFiles.length > 0 ? 'text-burgundy-700' : 'text-slate-400'
              }`}
            />
            {selectedFiles.length > 0 ? (
              <div className="truncate text-slate-700">
                <strong className="text-burgundy-950">
                  {selectedFiles.length} file{selectedFiles.length !== 1 ? 's' : ''} ready to compile:
                </strong>{' '}
                <span className="font-mono text-burgundy-700 font-medium">
                  {activeFilenames.slice(0, 3).join(', ')}
                  {activeFilenames.length > 3 ? ` (+${activeFilenames.length - 3} more)` : ''}
                </span>
              </div>
            ) : (
              <span className="text-slate-500">
                No files selected yet. Drop multiple files above or pick from History.
              </span>
            )}
          </div>

          <button
            onClick={onOpenHistory}
            className="text-xs text-burgundy-700 hover:text-burgundy-900 font-semibold shrink-0 ml-2"
          >
            Change Selection
          </button>
        </div>

        {/* User Preference: Brief vs Detailed vs Ultra */}
        <div className="space-y-4 pt-2 border-t border-burgundy-200/70">
          <div className="space-y-2">
            <label className="text-[11px] font-semibold text-burgundy-900 flex items-center gap-1.5 uppercase tracking-wider">
              <SlidersHorizontal className="w-3.5 h-3.5 text-burgundy-700" />
              <span>Summary Depth Preference</span>
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {[
                {
                  key: 'brief',
                  label: 'Brief',
                  badge: detailLevel === 'brief' ? 'Active' : null,
                  desc: 'Quick cheat-sheet overview, top takeaways, and core terms.',
                  Icon: AlignLeft,
                },
                {
                  key: 'detailed',
                  label: 'Detailed',
                  badge: detailLevel === 'detailed' ? 'Active' : null,
                  desc: 'Thorough topic breakdowns, deep explanations, and glossary.',
                  Icon: AlignJustify,
                },
                {
                  key: 'ultra',
                  label: 'Ultra',
                  badge: 'Unlimited',
                  desc: 'No generation caps — compiles all topics, concepts, and full details.',
                  Icon: Zap,
                },
              ].map(({ key, label, badge, desc, Icon }) => {
                const isActive = detailLevel === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setDetailLevel(key)}
                    className={`p-3.5 rounded-xl border text-left transition flex items-start gap-3 ${
                      isActive
                        ? 'bg-gradient-to-br from-burgundy-700 to-burgundy-800 border-burgundy-700 text-white shadow-md shadow-burgundy-800/20'
                        : 'bg-white/60 border-burgundy-200 text-burgundy-900 hover:border-burgundy-400 hover:bg-burgundy-50/75'
                    }`}
                  >
                    <div
                      className={`p-2 rounded-lg shrink-0 ${
                        isActive ? 'bg-white/20 text-white' : 'bg-burgundy-100/80 text-burgundy-700'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold flex items-center gap-1.5">
                        <span>{label}</span>
                        {badge && (
                          <span
                            className={`text-[9px] px-1.5 py-0.5 rounded uppercase font-mono ${
                              isActive
                                ? 'bg-white/20 text-white'
                                : 'bg-burgundy-100 text-burgundy-800 border border-burgundy-200'
                            }`}
                          >
                            {badge}
                          </span>
                        )}
                      </div>
                      <p
                        className={`text-[11px] mt-0.5 leading-relaxed ${
                          isActive ? 'text-burgundy-100' : 'text-slate-600'
                        }`}
                      >
                        {desc}
                      </p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div className="flex-1">
              <label className="block text-[11px] font-semibold text-burgundy-900 mb-1">
                Optional Focus Topic / Keywords
              </label>
              <input
                type="text"
                placeholder="e.g. virtualization, P2P architecture, migration challenges (leave blank for full summary)"
                value={customFocus}
                onChange={(e) => setCustomFocus(e.target.value)}
                className="w-full glass-input rounded-xl px-3 py-2 text-xs"
              />
            </div>

            <button
              onClick={() => onGenerateSummary()}
              disabled={loading || selectedFiles.length === 0}
              className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-gradient-to-r from-burgundy-700 to-burgundy-800 hover:from-burgundy-600 hover:to-burgundy-700 text-white text-xs font-bold rounded-xl shadow-lg shadow-burgundy-900/20 transition-all transform hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed shrink-0"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>
                {loading
                  ? 'Compiling & Summarizing...'
                  : `Generate ${detailLevel === 'ultra' ? 'Ultra (Unlimited)' : detailLevel === 'detailed' ? 'Detailed' : 'Brief'} Summary`}
              </span>
            </button>
          </div>
        </div>
      </section>

      {/* Compiled Summary Output */}
      {summary && (
        <section id="summary-output" className="space-y-6">
          {/* Action Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-burgundy-200/70 pb-3 no-print">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-mono px-2.5 py-0.5 rounded font-bold bg-burgundy-100 text-burgundy-800 border border-burgundy-200">
                {summary.summary_id}
              </span>
              <span className="text-slate-600 font-medium">Mode:</span>
              {['brief', 'detailed', 'ultra'].map((lvl) => (
                <button
                  key={lvl}
                  onClick={() => {
                    if (summary.detail_level !== lvl) {
                      setDetailLevel(lvl);
                      onGenerateSummary(lvl);
                    }
                  }}
                  disabled={loading}
                  className={`px-2.5 py-0.5 rounded text-[11px] font-semibold uppercase font-mono transition ${
                    summary.detail_level === lvl
                      ? 'bg-burgundy-700 text-white shadow-sm'
                      : 'bg-white/75 text-burgundy-800 border border-burgundy-200 hover:bg-burgundy-50'
                  }`}
                >
                  {lvl}
                </button>
              ))}
            </div>

            <div className="flex items-center space-x-2">
              <button
                onClick={handleCopyMarkdown}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white/80 hover:bg-burgundy-50 text-xs text-burgundy-900 font-medium rounded-lg border border-burgundy-200 transition"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? 'Copied' : 'Copy MD'}</span>
              </button>

              <button
                onClick={handleDownloadMarkdown}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white/80 hover:bg-burgundy-50 text-xs text-burgundy-900 font-medium rounded-lg border border-burgundy-200 transition"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download .md</span>
              </button>

              <button
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-burgundy-700 hover:bg-burgundy-800 text-xs text-white font-semibold rounded-lg shadow transition"
              >
                <Printer className="w-3.5 h-3.5" />
                <span>Print / PDF</span>
              </button>
            </div>
          </div>

          {/* Printable / Readable Summary Sheet */}
          <div className="summary-sheet glass-panel bg-white/85 rounded-2xl p-6 sm:p-8 space-y-8">
            {/* Title & Meta */}
            <div className="border-b border-burgundy-200/70 pb-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-mono uppercase tracking-wider px-2.5 py-0.5 rounded-full border font-semibold bg-burgundy-50 text-burgundy-800 border-burgundy-200">
                  {summary.detail_level === 'ultra'
                    ? 'Ultra Exhaustive Study Compilation (Unlimited)'
                    : summary.detail_level === 'detailed'
                    ? 'Detailed Study Compilation'
                    : 'Brief Revision Sheet'}
                </span>
                <span className="text-[11px] font-mono text-slate-500">
                  {summary.generated_at} • {summary.model_engine}
                </span>
              </div>

              <h3 className="text-xl sm:text-2xl font-bold text-burgundy-950 tracking-tight">
                {summary.title}
              </h3>

              <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 font-mono">
                <span>📚 <strong className="text-burgundy-950">{summary.source_files.length}</strong> Files Compiled</span>
                <span>•</span>
                <span>📝 <strong className="text-burgundy-950">{summary.total_word_count.toLocaleString()}</strong> Source Words</span>
                <span>•</span>
                <span>📑 <strong className="text-burgundy-950">{summary.sections.length}</strong> Topic Sections</span>
                <span>•</span>
                <span>✅ <strong className="text-burgundy-950">{summary.key_takeaways.length}</strong> Takeaways</span>
                <span>•</span>
                <span>💡 <strong className="text-burgundy-950">{summary.key_concepts.length}</strong> Concepts</span>
              </div>

              {summary.top_themes?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  <Tag className="w-3.5 h-3.5 text-burgundy-700 mr-1" />
                  {summary.top_themes.map((theme, idx) => (
                    <span
                      key={idx}
                      className="text-[11px] px-2 py-0.5 rounded-md bg-white/80 text-burgundy-900 border border-burgundy-200 font-mono"
                    >
                      {theme}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Executive Overview */}
            <div className="space-y-2.5">
              <h4 className="text-sm font-bold uppercase tracking-wider text-burgundy-700 flex items-center gap-2">
                <Layers className="w-4 h-4" />
                <span>Executive Overview</span>
              </h4>
              <p className="text-sm leading-relaxed text-slate-800 glass-well rounded-xl p-4 sm:p-5 whitespace-pre-line">
                {summary.executive_overview}
              </p>
            </div>

            {/* Key Takeaways */}
            {summary.key_takeaways?.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-sm font-bold uppercase tracking-wider text-burgundy-700 flex items-center gap-2">
                  <ListChecks className="w-4 h-4" />
                  <span>Key Takeaways Across All Files</span>
                </h4>
                <ul className="space-y-2.5">
                  {summary.key_takeaways.map((point, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-3 p-3 rounded-xl glass-well text-xs sm:text-sm text-slate-800 leading-relaxed"
                    >
                      <span className="w-5 h-5 rounded-full bg-burgundy-100 text-burgundy-800 border border-burgundy-200 font-mono text-[11px] font-bold flex items-center justify-center shrink-0 mt-0.5">
                        {idx + 1}
                      </span>
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Compiled Document Sections */}
            {summary.sections?.length > 0 && (
              <div className="space-y-4">
                <h4 className="text-sm font-bold uppercase tracking-wider text-burgundy-700 flex items-center gap-2">
                  <FileText className="w-4 h-4" />
                  <span>
                    {summary.detail_level === 'ultra'
                      ? `Ultra Exhaustive Topic-by-Topic Compilation (${summary.sections.length} Sections)`
                      : summary.detail_level === 'detailed'
                      ? 'Detailed Section-by-Section Compilation'
                      : 'Document Highlights'}
                  </span>
                </h4>

                <div className="space-y-4">
                  {summary.sections.map((sec, idx) => (
                    <div
                      key={idx}
                      className="glass-card rounded-xl p-5 space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-burgundy-200/70">
                        <h5 className="text-sm font-bold text-burgundy-950">{sec.title}</h5>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-burgundy-50 border border-burgundy-200 text-burgundy-800">
                          {sec.source_files.join(', ')}
                        </span>
                      </div>

                      <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                        {sec.summary}
                      </p>

                      {sec.bullet_points?.length > 0 && (
                        <ul className="list-disc list-inside space-y-1.5 text-xs text-slate-700 pl-1">
                          {sec.bullet_points.map((bp, bIdx) => (
                            <li key={bIdx} className="leading-relaxed">
                              {bp}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Key Concepts & Definitions Glossary */}
            {summary.key_concepts?.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-sm font-bold uppercase tracking-wider text-burgundy-700 flex items-center gap-2">
                  <BookOpen className="w-4 h-4" />
                  <span>Key Concepts & Definitions</span>
                </h4>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {summary.key_concepts.map((kc, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded-xl glass-well space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-burgundy-800">{kc.term}</span>
                        <span className="text-[10px] font-mono text-slate-500 truncate max-w-[140px]">
                          {kc.source_file}
                        </span>
                      </div>
                      <p className="text-xs text-slate-700 leading-relaxed">{kc.definition}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Documents Coverage Footer */}
            {summary.documents_analyzed?.length > 0 && (
              <div className="pt-4 border-t border-burgundy-200/70 space-y-2">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-burgundy-800">
                  Compiled Source Materials
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {summary.documents_analyzed.map((doc, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-xl glass-well flex items-center justify-between text-xs"
                    >
                      <div className="truncate pr-2">
                        <div className="font-mono font-semibold text-burgundy-950 truncate">
                          {doc.filename}
                        </div>
                        <div className="text-[11px] text-slate-500 truncate">
                          {doc.top_topics?.slice(0, 2).join(' • ') || 'Study document'}
                        </div>
                      </div>
                      <div className="text-right font-mono text-[11px] text-slate-600 shrink-0">
                        <div>{doc.word_count.toLocaleString()} words</div>
                        <div className="text-slate-400">{doc.pages_or_sections} sections</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
