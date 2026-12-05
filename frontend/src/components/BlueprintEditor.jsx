import React, { useState } from 'react';
import { Sliders, CheckSquare, Sparkles, AlertCircle, FileCheck, Layers } from 'lucide-react';

export default function BlueprintEditor({ blueprint, onUpdate, onConfirm, generating }) {
  const [formData, setFormData] = useState(blueprint);

  const handleChange = (field, value) => {
    const updated = { ...formData, [field]: value };
    setFormData(updated);
    if (onUpdate) onUpdate(updated);
  };

  const handleBloomChange = (level, val) => {
    const updatedBlooms = { ...formData.blooms_distribution, [level]: parseInt(val) || 0 };
    const updated = { ...formData, blooms_distribution: updatedBlooms };
    setFormData(updated);
    if (onUpdate) onUpdate(updated);
  };

  return (
    <div className="bg-slate-900 border border-slate-700/80 rounded-2xl p-6 shadow-2xl backdrop-blur relative overflow-hidden">
      {/* Blueprint Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1.5 rounded-lg bg-sky-500/10 text-sky-400">
              <Sliders className="w-5 h-5" />
            </span>
            <h2 className="text-xl font-bold text-white tracking-tight">Examination Blueprint & Schema</h2>
          </div>
          <p className="text-sm text-slate-400 mt-1">
            Please review and confirm the exam specification before generating the predicted paper.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-sky-500/10 text-sky-300 border border-sky-500/30">
            Total Marks: {formData.total_marks}
          </span>
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-purple-500/10 text-purple-300 border border-purple-500/30">
            5 Units x 20 Marks
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 my-6">
        {/* Basic Config */}
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">Subject Name</label>
            <input
              type="text"
              value={formData.subject}
              onChange={(e) => handleChange('subject', e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-sky-500 font-medium"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">Course Code</label>
            <input
              type="text"
              value={formData.course_code}
              onChange={(e) => handleChange('course_code', e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-sky-500 font-mono"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">Target Difficulty</label>
            <select
              value={formData.difficulty}
              onChange={(e) => handleChange('difficulty', e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-sky-500 font-medium"
            >
              <option value="Foundational">Foundational (Standard pass-oriented)</option>
              <option value="Standard">Standard (Realistic University exam)</option>
              <option value="Challenging">Challenging (Rigorous scenario analysis)</option>
            </select>
          </div>
        </div>

        {/* Exam Structure Visualization */}
        <div className="space-y-3 bg-slate-800/40 p-4 rounded-xl border border-slate-800">
          <h4 className="text-xs font-semibold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
            <Layers className="w-4 h-4 text-sky-400" />
            Confirmed Exam Pattern
          </h4>

          <div className="space-y-2 text-xs">
            <div className="p-2.5 rounded-lg bg-slate-800/90 border border-slate-700 flex justify-between items-center">
              <span className="font-semibold text-slate-200">Unit 1 (20 Marks)</span>
              <span className="font-mono text-sky-300 font-medium">Q1 [10M+10M] OR Q2 [10M+10M]</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-800/90 border border-slate-700 flex justify-between items-center">
              <span className="font-semibold text-slate-200">Unit 2 (20 Marks)</span>
              <span className="font-mono text-sky-300 font-medium">Q3 [10M+10M] OR Q4 [10M+10M]</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-800/90 border border-slate-700 flex justify-between items-center">
              <span className="font-semibold text-slate-200">Unit 3 (20 Marks)</span>
              <span className="font-mono text-sky-300 font-medium">Q5 [10M+10M] OR Q6 [10M+10M]</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-800/90 border border-slate-700 flex justify-between items-center">
              <span className="font-semibold text-slate-200">Unit 4 (20 Marks)</span>
              <span className="font-mono text-sky-300 font-medium">Q7 [10M+10M] OR Q8 [10M+10M]</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-800/90 border border-slate-700 flex justify-between items-center">
              <span className="font-semibold text-slate-200">Unit 5 (20 Marks)</span>
              <span className="font-mono text-sky-300 font-medium">Q9 [10M+10M] OR Q10 [10M+10M]</span>
            </div>
          </div>
        </div>

        {/* Bloom's Distribution Settings */}
        <div className="space-y-3 bg-slate-800/40 p-4 rounded-xl border border-slate-800">
          <h4 className="text-xs font-semibold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
            <CheckSquare className="w-4 h-4 text-emerald-400" />
            Bloom's Weightage (%)
          </h4>

          {Object.entries(formData.blooms_distribution || {}).map(([level, val]) => (
            <div key={level} className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-slate-300 font-medium">{level}</span>
                <span className="text-sky-300 font-mono font-semibold">{val}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="60"
                step="5"
                value={val}
                onChange={(e) => handleBloomChange(level, e.target.value)}
                className="w-full h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-sky-500"
              />
            </div>
          ))}
        </div>
      </div>

      {/* Confirmation & Generation CTA */}
      <div className="pt-4 border-t border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <FileCheck className="w-4 h-4 text-emerald-400 shrink-0" />
          <span>Clicking generate will trigger the AI forensic reasoning agent on the approved blueprint.</span>
        </div>

        <button
          onClick={() => onConfirm(formData)}
          disabled={generating}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-6 py-3 bg-gradient-to-r from-sky-500 via-indigo-500 to-purple-600 hover:from-sky-400 hover:to-purple-500 text-white font-bold rounded-xl text-sm shadow-xl shadow-sky-500/25 transition-all transform hover:-translate-y-0.5 disabled:opacity-60 disabled:cursor-not-allowed"
        >
          <Sparkles className="w-4 h-4 animate-spin-slow" />
          <span>{generating ? 'Predicting & Generating Exam Paper...' : 'Confirm Blueprint & Predict Exam Paper'}</span>
        </button>
      </div>
    </div>
  );
}

