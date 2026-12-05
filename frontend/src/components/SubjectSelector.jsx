import React, { useState } from 'react';
import { BookOpen, Calendar, FileText, Upload, CheckCircle2 } from 'lucide-react';

export default function SubjectSelector({ subjects, selectedSubject, onSelect, onUploadSuccess }) {
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState('');

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadMsg('');
    const formData = new FormData();
    formData.append('subject_id', selectedSubject);
    formData.append('file', file);

    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();
      setUploadMsg(`Uploaded ${file.name} successfully!`);
      if (onUploadSuccess) onUploadSuccess();
    } catch (err) {
      setUploadMsg('Failed to upload file.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="bg-slate-900/60 border border-slate-800 rounded-2xl p-6 shadow-xl backdrop-blur">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
        <div>
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-sky-400" />
            Select Examination Subject
          </h2>
          <p className="text-sm text-slate-400">Choose a subject to examine historical question paper trends.</p>
        </div>

        {/* Upload Custom PYQ Button */}
        <label className="cursor-pointer inline-flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-xl text-xs font-medium text-slate-200 transition">
          <Upload className="w-4 h-4 text-sky-400" />
          <span>{uploading ? 'Uploading...' : 'Upload Past Year Paper (.pdf, .md)'}</span>
          <input
            type="file"
            accept=".pdf,.md,.txt"
            onChange={handleFileUpload}
            className="hidden"
            disabled={uploading}
          />
        </label>
      </div>

      {uploadMsg && (
        <div className="mb-4 p-3 bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-xs rounded-xl flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          {uploadMsg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {subjects.map((sub) => {
          const isSelected = selectedSubject === sub.id;
          return (
            <div
              key={sub.id}
              onClick={() => onSelect(sub.id)}
              className={`cursor-pointer p-4 rounded-xl border transition-all ${
                isSelected
                  ? 'bg-sky-500/10 border-sky-500 shadow-md shadow-sky-500/10 ring-1 ring-sky-500/30'
                  : 'bg-slate-800/40 border-slate-800 hover:border-slate-700 hover:bg-slate-800/80'
              }`}
            >
              <div className="flex items-start justify-between">
                <div>
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-sky-300 font-semibold border border-slate-700">
                    {sub.code}
                  </span>
                  <h3 className="text-base font-medium text-white mt-2">{sub.name}</h3>
                  <p className="text-xs text-slate-400 mt-1">{sub.semester}</p>
                </div>
                <div className="text-right">
                  <span className="inline-flex items-center gap-1 text-xs text-slate-300 bg-slate-800/90 px-2.5 py-1 rounded-full border border-slate-700">
                    <FileText className="w-3.5 h-3.5 text-sky-400" />
                    {sub.paper_count} PYQs Ingested
                  </span>
                </div>
              </div>

              {sub.papers && sub.papers.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-800/80 flex flex-wrap gap-1.5">
                  {sub.papers.map((p, idx) => (
                    <span
                      key={idx}
                      className="text-[11px] bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-slate-700/60 font-mono"
                    >
                      {p.filename}
                    </span>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

