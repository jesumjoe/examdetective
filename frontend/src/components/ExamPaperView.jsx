import React, { useState } from 'react';
import { Printer, Copy, Check, Info, HelpCircle, Sparkles } from 'lucide-react';

export default function ExamPaperView({ exam }) {
  const [copied, setCopied] = useState(false);
  const [expandedRationales, setExpandedRationales] = useState({});

  if (!exam) return null;

  const toggleRationale = (ref) => {
    setExpandedRationales((prev) => ({
      ...prev,
      [ref]: !prev[ref],
    }));
  };

  const handlePrint = () => {
    window.print();
  };

  const handleCopyMarkdown = () => {
    let md = `# ${exam.blueprint.subject} (${exam.blueprint.course_code})\n`;
    md += `Time: ${exam.blueprint.duration_hours} Hours | Max Marks: ${exam.blueprint.total_marks}\n\n`;
    md += `## Instructions\n`;
    exam.instructions.forEach((ins) => (md += `- ${ins}\n`));
    md += `\n---\n\n`;

    exam.unit_pairs.forEach((pair) => {
      md += `### MODULE / UNIT ${pair.unit}: ${pair.title || ''}\n\n`;
      md += `**Q${pair.question_first.q_num}:**\n`;
      pair.question_first.sub_questions.forEach((sub) => {
        md += `- **(${sub.sub_id})** ${sub.text} **[${sub.marks} Marks]**\n`;
      });
      md += `\n**OR**\n\n`;
      md += `**Q${pair.question_second.q_num}:**\n`;
      pair.question_second.sub_questions.forEach((sub) => {
        md += `- **(${sub.sub_id})** ${sub.text} **[${sub.marks} Marks]**\n`;
      });
      md += `\n---\n\n`;
    });

    navigator.clipboard.writeText(md);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Action Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-xl bg-slate-900 border border-slate-800 no-print">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold px-2.5 py-1 rounded bg-sky-500/10 text-sky-400 border border-sky-500/20 font-mono">
            {exam.id}
          </span>
          <span className="text-xs text-slate-400">Generated on {exam.generated_at}</span>
          <span className="text-xs text-slate-500 hidden sm:inline">|</span>
          <span className="text-xs text-emerald-400 font-medium hidden sm:inline">
            Engine: {exam.model_engine}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleCopyMarkdown}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 border border-slate-700 transition"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span>{copied ? 'Copied Markdown' : 'Copy Markdown'}</span>
          </button>

          <button
            onClick={handlePrint}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-xs font-semibold text-white shadow-md shadow-sky-600/20 transition"
          >
            <Printer className="w-3.5 h-3.5" />
            <span>Print / Save PDF</span>
          </button>
        </div>
      </div>

      {/* University Question Paper Document */}
      <div className="exam-sheet bg-white text-slate-900 p-8 sm:p-12 rounded-2xl shadow-2xl border border-slate-200 max-w-4xl mx-auto font-serif">
        {/* Exam Paper Header */}
        <div className="text-center pb-6 border-b-2 border-slate-900">
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight uppercase">
            B.Tech Degree Examination - 2026/2027
          </h1>
          <h2 className="text-base sm:text-lg font-semibold uppercase text-slate-800 mt-1">
            Seventh Semester - Computer Science and Engineering
          </h2>
          <h3 className="text-lg font-bold text-slate-900 mt-2">
            {exam.blueprint.course_code} - {exam.blueprint.subject.toUpperCase()}
          </h3>

          <div className="flex justify-between items-center text-sm font-semibold mt-4 px-2">
            <span>Duration: {exam.blueprint.duration_hours} Hours</span>
            <span>Maximum Marks: {exam.blueprint.total_marks}</span>
          </div>
        </div>

        {/* Instructions */}
        <div className="my-6 p-4 bg-slate-50 border border-slate-300 rounded-lg text-xs leading-relaxed font-sans">
          <p className="font-bold uppercase tracking-wider text-slate-900 mb-1">Instructions to Candidates:</p>
          <ol className="list-decimal list-inside space-y-1 text-slate-700">
            {exam.instructions.map((ins, i) => (
              <li key={i}>{ins}</li>
            ))}
          </ol>
        </div>

        {/* 5 Units with (Q1 or Q2), (Q3 or Q4), etc. */}
        <div className="space-y-8">
          {exam.unit_pairs.map((pair) => (
            <div key={pair.unit} className="pt-4 border-t border-slate-300">
              <div className="text-center mb-6">
                <span className="font-sans font-bold text-xs uppercase tracking-widest text-slate-600 bg-slate-100 px-3 py-1 rounded-full border border-slate-200">
                  MODULE / UNIT {pair.unit}: {pair.title || ''}
                </span>
              </div>

              {/* Question A (e.g. Q1) */}
              <div className="space-y-4">
                <div className="font-bold text-base text-slate-900 font-sans">
                  Q{pair.question_first.q_num}:
                </div>
                <div className="space-y-3 pl-4">
                  {pair.question_first.sub_questions.map((sub) => {
                    const ref = `Q${pair.question_first.q_num}(${sub.sub_id})`;
                    return (
                      <div key={sub.sub_id} className="group">
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1 text-sm leading-relaxed text-slate-800">
                            <span className="font-bold mr-2">({sub.sub_id})</span>
                            <span>{sub.text}</span>
                          </div>
                          <div className="flex items-center gap-2 shrink-0 no-print font-sans">
                            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-sky-100 text-sky-800 font-mono">
                              {sub.blooms_level}
                            </span>
                            {sub.predicted_probability && (
                              <button
                                onClick={() => toggleRationale(ref)}
                                title="Click to view forensic prediction rationale"
                                className="text-xs font-semibold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 hover:bg-emerald-200 transition font-mono flex items-center gap-1"
                              >
                                <Sparkles className="w-3 h-3 text-emerald-600" />
                                {Math.round(sub.predicted_probability * 100)}% Prob
                              </button>
                            )}
                          </div>
                          <div className="font-bold text-sm text-slate-900 shrink-0 font-sans">
                            [{sub.marks} Marks]
                          </div>
                        </div>

                        {/* Rationale Drawer */}
                        {expandedRationales[ref] && sub.rationale && (
                          <div className="mt-2 p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 font-sans no-print flex items-start gap-2">
                            <Info className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                            <div>
                              <span className="font-bold">Forensic Reason:</span> {sub.rationale}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* OR Divider */}
              <div className="my-6 flex items-center justify-center">
                <div className="border-t border-slate-400 w-1/3"></div>
                <span className="mx-4 font-sans font-bold text-sm uppercase text-slate-800 tracking-widest">
                  OR
                </span>
                <div className="border-t border-slate-400 w-1/3"></div>
              </div>

              {/* Question B (e.g. Q2) */}
              <div className="space-y-4">
                <div className="font-bold text-base text-slate-900 font-sans">
                  Q{pair.question_second.q_num}:
                </div>
                <div className="space-y-3 pl-4">
                  {pair.question_second.sub_questions.map((sub) => {
                    const ref = `Q${pair.question_second.q_num}(${sub.sub_id})`;
                    return (
                      <div key={sub.sub_id} className="group">
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1 text-sm leading-relaxed text-slate-800">
                            <span className="font-bold mr-2">({sub.sub_id})</span>
                            <span>{sub.text}</span>
                          </div>
                          <div className="flex items-center gap-2 shrink-0 no-print font-sans">
                            <span className="text-xs font-semibold px-2 py-0.5 rounded bg-sky-100 text-sky-800 font-mono">
                              {sub.blooms_level}
                            </span>
                            {sub.predicted_probability && (
                              <button
                                onClick={() => toggleRationale(ref)}
                                title="Click to view forensic prediction rationale"
                                className="text-xs font-semibold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 hover:bg-emerald-200 transition font-mono flex items-center gap-1"
                              >
                                <Sparkles className="w-3 h-3 text-emerald-600" />
                                {Math.round(sub.predicted_probability * 100)}% Prob
                              </button>
                            )}
                          </div>
                          <div className="font-bold text-sm text-slate-900 shrink-0 font-sans">
                            [{sub.marks} Marks]
                          </div>
                        </div>

                        {/* Rationale Drawer */}
                        {expandedRationales[ref] && sub.rationale && (
                          <div className="mt-2 p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 font-sans no-print flex items-start gap-2">
                            <Info className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                            <div>
                              <span className="font-bold">Forensic Reason:</span> {sub.rationale}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="mt-12 pt-6 border-t border-slate-300 text-center text-xs text-slate-500 font-sans">
          --- End of Question Paper ---
        </div>
      </div>
    </div>
  );
}

