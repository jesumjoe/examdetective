import React from 'react';
import { Search, Sparkles, ShieldCheck, Cpu } from 'lucide-react';

export default function Navbar({ health }) {
  return (
    <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-sky-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-sky-500/20">
            <Search className="w-5 h-5 text-white stroke-[2.5]" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold text-lg text-white tracking-tight">ExamDetective</span>
              <span className="text-xs bg-sky-500/10 text-sky-400 font-semibold px-2 py-0.5 rounded-full border border-sky-500/20">
                Multimodal AI Agent
              </span>
            </div>
            <p className="text-xs text-slate-400">Forensic PYQ Pattern Analysis & Exam Predictor</p>
          </div>
        </div>

        <div className="flex items-center space-x-4">
          <div className="hidden md:flex items-center space-x-2 bg-slate-800/80 px-3 py-1.5 rounded-lg border border-slate-700/60 text-xs">
            <Cpu className="w-3.5 h-3.5 text-sky-400" />
            <span className="text-slate-300 font-medium">Model:</span>
            <span className="text-sky-300 font-semibold">{health?.active_model || 'Qwen/Qwen2.5-72B-Instruct'}</span>
          </div>

          <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded-full text-xs font-medium border bg-emerald-500/10 text-emerald-400 border-emerald-500/20">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
            <span>{health?.huggingface_connected ? 'Hugging Face API Ready' : 'Inference Engine Ready'}</span>
          </div>
        </div>
      </div>
    </header>
  );
}

