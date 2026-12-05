import React, { useState } from 'react';
import { Award, CheckCircle2, FileText, ChevronRight, Layers } from 'lucide-react';

export default function SolutionRubricView({ exam }) {
  const [selectedQuestion, setSelectedQuestion] = useState('Q1(a)');

  if (!exam || !exam.solutions) return null;

  const solutionList = Object.entries(exam.solutions);
  const currentSol = exam.solutions[selectedQuestion] || solutionList[0]?.[1];

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-xl backdrop-blur">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800 mb-6">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Award className="w-5 h-5 text-amber-400" />
            Model Answers & 10-Mark Rubric Breakdown
          </h2>
          <p className="text-sm text-slate-400">
            Step-by-step grading rubrics and solution criteria for professors and students.
          </p>
        </div>

        <span className="text-xs font-semibold px-3 py-1 bg-amber-500/10 text-amber-300 border border-amber-500/20 rounded-full font-mono">
          10 Marks Per Question Split
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Question Selector List */}
        <div className="space-y-1.5 max-h-[600px] overflow-y-auto pr-2">
          {solutionList.map(([ref, sol]) => {
            const isSelected = selectedQuestion === ref;
            return (
              <button
                key={ref}
                onClick={() => setSelectedQuestion(ref)}
                className={`w-full text-left p-3 rounded-xl border text-xs font-medium transition flex items-center justify-between ${
                  isSelected
                    ? 'bg-sky-500/20 border-sky-500 text-white font-bold'
                    : 'bg-slate-800/40 border-slate-800 text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-sky-400 shrink-0" />
                  <span>{ref}</span>
                </div>
                <ChevronRight className="w-4 h-4 opacity-50" />
              </button>
            );
          })}
        </div>

        {/* Selected Solution & Rubric View */}
        <div className="lg:col-span-3 space-y-6 bg-slate-800/30 p-6 rounded-xl border border-slate-800">
          {currentSol ? (
            <>
              <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                <span className="text-base font-bold text-sky-400 font-mono">
                  {currentSol.question_ref} Solution & Evaluation Rubric
                </span>
                <span className="text-xs bg-slate-800 text-slate-300 px-2.5 py-1 rounded font-mono">
                  Total: 10 Marks
                </span>
              </div>

              {/* Rubric Breakdown (10 Marks) */}
              <div className="space-y-3">
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  Official Step-by-Step Marking Rubric (10 Marks Total)
                </h4>

                <div className="overflow-hidden rounded-xl border border-slate-700/80">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-800 text-slate-300 font-semibold border-b border-slate-700">
                      <tr>
                        <th className="py-2.5 px-3">Evaluation Step / Criterion</th>
                        <th className="py-2.5 px-3">Detailed Scoring Expectation</th>
                        <th className="py-2.5 px-3 text-right">Marks</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 text-slate-300">
                      {currentSol.rubric?.map((item, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="py-2.5 px-3 font-semibold text-white">{item.step}</td>
                          <td className="py-2.5 px-3 text-slate-400">{item.criteria}</td>
                          <td className="py-2.5 px-3 text-right font-mono font-bold text-sky-300">
                            +{item.marks} M
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Key Diagram Expectation */}
              {currentSol.key_diagram_points && (
                <div className="p-3.5 bg-sky-500/10 border border-sky-500/20 rounded-xl text-xs text-sky-200 space-y-1">
                  <span className="font-bold flex items-center gap-1.5 text-sky-300">
                    <Layers className="w-4 h-4" />
                    Diagram & Visual Expectation:
                  </span>
                  <p className="text-slate-300">{currentSol.key_diagram_points}</p>
                </div>
              )}

              {/* Model Answer */}
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                  Model Solution Key
                </h4>
                <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-300 leading-relaxed space-y-3 whitespace-pre-line">
                  {currentSol.model_answer}
                </div>
              </div>
            </>
          ) : (
            <div className="text-center py-12 text-slate-500 text-sm">Select a question to view its solution rubric.</div>
          )}
        </div>
      </div>
    </div>
  );
}

