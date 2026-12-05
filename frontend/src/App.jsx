import React, { useState, useEffect } from 'react';
import { 
  FileText, Upload, Sparkles, Check, Copy, Printer, 
  Trash2, Settings, CheckSquare, Square, Layers, 
  BookOpen, Award, AlertCircle, FileUp, Brain,
  HelpCircle, CheckCircle2, XCircle, ArrowRight, 
  ArrowLeft, RotateCcw, Clock, Compass, Lightbulb, 
  Zap, Send, BookCheck, ShieldAlert, Cpu, History,
  FolderOpen, X, Image as ImageIcon, Video as VideoIcon, KeyRound
} from 'lucide-react';
import SummarizerView from './components/SummarizerView';
import ImageGeneratorView from './components/ImageGeneratorView';
import VideoGeneratorView from './components/VideoGeneratorView';

export default function App() {
  // Navigation mode: 'qp' | 'quiz' | 'summary' | 'image' | 'video' | 'tbd'
  const [navMode, setNavMode] = useState('qp');

  // Shared file state
  const [files, setFiles] = useState([]);
  const [selectedFilePaths, setSelectedFilePaths] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [showHistoryModal, setShowHistoryModal] = useState(false);

  // Google AI Studio key & status state
  const [aiStudioStatus, setAiStudioStatus] = useState({
    connected: false,
    key_preview: null,
    text_model: 'gemini-2.5-flash',
    image_model: 'gemini-2.5-flash-image',
    video_model: 'veo-3.1-generate-preview',
    tts_model: 'gemini-2.5-flash-preview-tts',
  });
  const [showAiStudioModal, setShowAiStudioModal] = useState(false);
  const [geminiKeyInput, setGeminiKeyInput] = useState('');
  const [savingAiStudioKey, setSavingAiStudioKey] = useState(false);
  const [aiStudioError, setAiStudioError] = useState('');

  // --- QP Generator State ---
  const [subjectName, setSubjectName] = useState('');
  const [courseCode, setCourseCode] = useState('');
  const [showBlueprintModal, setShowBlueprintModal] = useState(false);
  const [blueprint, setBlueprint] = useState({
    subject: "Subject",
    course_code: "COURSE101",
    total_marks: 100,
    units_count: 5,
    marks_per_unit: 20,
    sub_questions_per_main: 2,
    marks_per_sub_question: 10,
    choice_rule: "Answer ONE full question from each unit (Q1 or Q2, Q3 or Q4, Q5 or Q6, Q7 or Q8, Q9 or Q10)",
    difficulty: "Standard"
  });
  const [generating, setGenerating] = useState(false);
  const [exam, setExam] = useState(null);
  const [activeTab, setActiveTab] = useState('paper'); // 'paper' | 'solutions'
  const [copied, setCopied] = useState(false);
  const [selectedSolutionKey, setSelectedSolutionKey] = useState('Q1(a)');

  // --- QuizTime State ---
  const [quizSelectedFiles, setQuizSelectedFiles] = useState([]);
  const [quizLoading, setQuizLoading] = useState(false);
  const [quiz, setQuiz] = useState(null);
  const [currentQIndex, setCurrentQIndex] = useState(0);
  const [userAnswers, setUserAnswers] = useState({}); // { [qId]: { answer, isCorrect, submitted } }
  const [fillInInput, setFillInInput] = useState('');
  const [quizViewMode, setQuizViewMode] = useState('interactive'); // 'interactive' | 'worksheet'

  // --- Summarizer State ---
  const [summarySelectedFiles, setSummarySelectedFiles] = useState([]);
  const [summaryDetailLevel, setSummaryDetailLevel] = useState('brief'); // 'brief' | 'detailed'
  const [summaryCustomFocus, setSummaryCustomFocus] = useState('');
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryData, setSummaryData] = useState(null);

  // --- Image & Video Studio Linked Study Files ---
  const [imageSelectedFiles, setImageSelectedFiles] = useState([]);
  const [videoSelectedFiles, setVideoSelectedFiles] = useState([]);

  const fetchAiStudioStatus = async () => {
    try {
      const res = await fetch('/api/settings/google-ai-studio');
      if (res.ok) {
        const data = await res.json();
        setAiStudioStatus(data);
      }
    } catch (e) {
      console.error('Failed to check Google AI Studio status', e);
    }
  };

  const handleSaveAiStudioKey = async (e) => {
    if (e) e.preventDefault();
    setAiStudioError('');
    setSavingAiStudioKey(true);
    try {
      const res = await fetch('/api/settings/google-ai-studio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: geminiKeyInput.trim(), verify: Boolean(geminiKeyInput.trim()) }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Invalid Google AI Studio API key.');
      }
      setAiStudioStatus(data);
      setGeminiKeyInput('');
      setShowAiStudioModal(false);
    } catch (err) {
      setAiStudioError(err.message || 'Could not save Google AI Studio API key.');
    } finally {
      setSavingAiStudioKey(false);
    }
  };

  useEffect(() => {
    fetchUploadedFiles();
    fetchAiStudioStatus();
  }, []);

  const fetchUploadedFiles = async (autoSelectNames = null) => {
    try {
      const res = await fetch('/api/files');
      const data = await res.json();
      if (data.files) {
        setFiles(data.files);

        const namesList = Array.isArray(autoSelectNames)
          ? autoSelectNames
          : autoSelectNames
          ? [autoSelectNames]
          : [];

        if (namesList.length > 0) {
          const matched = data.files.filter(f => namesList.includes(f.filename));
          if (matched.length > 0) {
            const newPaths = matched.map(f => f.path);
            setSelectedFilePaths(prev => Array.from(new Set([...prev, ...newPaths])));
            setQuizSelectedFiles(prev => Array.from(new Set([...prev, ...newPaths])));
            setSummarySelectedFiles(prev => Array.from(new Set([...prev, ...newPaths])));
            setImageSelectedFiles(prev => Array.from(new Set([...prev, ...newPaths])));
            setVideoSelectedFiles(prev => Array.from(new Set([...prev, ...newPaths])));
            const firstMatch = matched[0];
            if (firstMatch.detected_subject && firstMatch.detected_subject !== "Subject") {
              setSubjectName(firstMatch.detected_subject);
              setBlueprint(prev => ({ ...prev, subject: firstMatch.detected_subject }));
            }
          }
        } else if (selectedFilePaths.length === 0 && data.files.length > 0) {
          const allPaths = data.files.map(f => f.path);
          setSelectedFilePaths(allPaths);
          setQuizSelectedFiles(allPaths);
          setSummarySelectedFiles(allPaths);
          setImageSelectedFiles(allPaths);
          setVideoSelectedFiles(allPaths);
          const first = data.files[0];
          if (first.detected_subject && first.detected_subject !== "Subject") {
            setSubjectName(first.detected_subject);
            setBlueprint(prev => ({ ...prev, subject: first.detected_subject }));
          }
        }
      }
    } catch (e) {
      console.error('Failed to load files', e);
    }
  };

  const handleFileUpload = async (fileInput) => {
    const fileList = fileInput instanceof FileList
      ? Array.from(fileInput)
      : Array.isArray(fileInput)
      ? fileInput
      : fileInput
      ? [fileInput]
      : [];
    if (fileList.length === 0) return;

    setUploading(true);
    const uploadedNames = [];
    const errors = [];

    try {
      await Promise.all(
        fileList.map(async (file) => {
          const formData = new FormData();
          formData.append('file', file);
          const res = await fetch('/api/upload', {
            method: 'POST',
            body: formData,
          });
          if (!res.ok) {
            const errJson = await res.json().catch(() => ({}));
            errors.push(`${file.name}: ${errJson.detail || `Server returned ${res.status}`}`);
            return;
          }
          uploadedNames.push(file.name);
        })
      );

      if (uploadedNames.length > 0) {
        await fetchUploadedFiles(uploadedNames);
      }
      if (errors.length > 0) {
        alert(`Some uploads failed:\n${errors.join('\n')}`);
      }
    } catch (err) {
      alert(`Upload failed: ${err.message || 'Check server connection'}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteFile = async (filename, e) => {
    e.stopPropagation();
    try {
      await fetch(`/api/files/${encodeURIComponent(filename)}`, {
        method: 'DELETE',
      });
      setSelectedFilePaths(prev => prev.filter(p => !p.endsWith(filename)));
      setQuizSelectedFiles(prev => prev.filter(p => !p.endsWith(filename)));
      setSummarySelectedFiles(prev => prev.filter(p => !p.endsWith(filename)));
      setImageSelectedFiles(prev => prev.filter(p => !p.endsWith(filename)));
      setVideoSelectedFiles(prev => prev.filter(p => !p.endsWith(filename)));
      await fetchUploadedFiles();
    } catch (err) {
      console.error("Delete failed", err);
    }
  };

  const modeFileConfig = {
    qp: {
      label: 'QP Generator',
      selected: selectedFilePaths,
      setSelected: setSelectedFilePaths,
      checkedCard: 'bg-burgundy-50/90 border-burgundy-700 text-burgundy-950 shadow-sm',
      checkboxColor: 'text-burgundy-700',
      buttonBg: 'bg-burgundy-700 hover:bg-burgundy-800',
    },
    quiz: {
      label: 'QuizTime',
      selected: quizSelectedFiles,
      setSelected: setQuizSelectedFiles,
      checkedCard: 'bg-burgundy-50/90 border-burgundy-700 text-burgundy-950 shadow-sm',
      checkboxColor: 'text-burgundy-700',
      buttonBg: 'bg-burgundy-700 hover:bg-burgundy-800',
    },
    summary: {
      label: 'Summarizer',
      selected: summarySelectedFiles,
      setSelected: setSummarySelectedFiles,
      checkedCard: 'bg-burgundy-50/90 border-burgundy-700 text-burgundy-950 shadow-sm',
      checkboxColor: 'text-burgundy-700',
      buttonBg: 'bg-burgundy-700 hover:bg-burgundy-800',
    },
    image: {
      label: 'Image Studio',
      selected: imageSelectedFiles,
      setSelected: setImageSelectedFiles,
      checkedCard: 'bg-burgundy-50/90 border-burgundy-700 text-burgundy-950 shadow-sm',
      checkboxColor: 'text-burgundy-700',
      buttonBg: 'bg-burgundy-700 hover:bg-burgundy-800',
    },
    video: {
      label: 'Video Studio',
      selected: videoSelectedFiles,
      setSelected: setVideoSelectedFiles,
      checkedCard: 'bg-burgundy-50/90 border-burgundy-700 text-burgundy-950 shadow-sm',
      checkboxColor: 'text-burgundy-700',
      buttonBg: 'bg-burgundy-700 hover:bg-burgundy-800',
    },
  };
  const activeFileMode = modeFileConfig[navMode] || modeFileConfig.qp;

  const toggleActiveFile = (filePath) => {
    const { selected, setSelected } = activeFileMode;
    if (selected.includes(filePath)) {
      setSelected(selected.filter(p => p !== filePath));
    } else {
      setSelected([...selected, filePath]);
    }
  };

  const toggleActiveSelectAll = () => {
    const { selected, setSelected } = activeFileMode;
    if (selected.length === files.length) {
      setSelected([]);
    } else {
      setSelected(files.map(f => f.path));
    }
  };

  // --- QP Generator Action ---
  const handleGenerate = async () => {
    if (selectedFilePaths.length === 0) {
      alert("Please upload or select at least one question paper file from History.");
      return;
    }

    setGenerating(true);
    try {
      const activeBlueprint = {
        ...blueprint,
        subject: subjectName.trim() || blueprint.subject,
        course_code: courseCode.trim() || blueprint.course_code
      };

      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          selected_files: selectedFilePaths,
          subject: activeBlueprint.subject,
          course_code: activeBlueprint.course_code,
          blueprint: activeBlueprint
        })
      });

      if (!res.ok) {
        throw new Error(`Generation failed with code ${res.status}`);
      }

      const data = await res.json();
      setExam(data);
      setShowBlueprintModal(false);
      setTimeout(() => {
        document.getElementById('exam-output')?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } catch (e) {
      alert("Failed to generate question paper. Please verify your selected files.");
    } finally {
      setGenerating(false);
    }
  };

  const handleCopyMarkdown = () => {
    if (!exam) return;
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

  // --- QuizTime Actions ---
  const handleGenerateQuiz = async () => {
    const targets = quizSelectedFiles.length > 0 ? quizSelectedFiles : selectedFilePaths;
    if (targets.length === 0) {
      alert("Please upload or select at least one notes/study material file from History.");
      return;
    }

    setQuizLoading(true);
    try {
      const res = await fetch('/api/quiz/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          selected_files: targets
        })
      });

      if (!res.ok) {
        throw new Error(`Quiz generation failed with code ${res.status}`);
      }

      const data = await res.json();
      setQuiz(data);
      setCurrentQIndex(0);
      setUserAnswers({});
      setFillInInput('');
      setTimeout(() => {
        document.getElementById('quiz-player')?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } catch (err) {
      alert("Failed to generate quiz. Please check your notes/material files.");
    } finally {
      setQuizLoading(false);
    }
  };

  const handleSelectMcq = (q, opt) => {
    if (userAnswers[q.id]?.submitted) return;
    const isCorrect = opt.trim() === q.correct_answer.trim();
    setUserAnswers(prev => ({
      ...prev,
      [q.id]: { answer: opt, isCorrect, submitted: true }
    }));
  };

  const handleFillInSubmit = (q) => {
    if (!fillInInput.trim() || userAnswers[q.id]?.submitted) return;
    const cleanUser = fillInInput.trim().toLowerCase();
    const cleanTarget = q.correct_answer.trim().toLowerCase();
    const isCorrect = cleanUser === cleanTarget || cleanTarget.includes(cleanUser) || cleanUser.includes(cleanTarget);
    setUserAnswers(prev => ({
      ...prev,
      [q.id]: { answer: fillInInput.trim(), isCorrect, submitted: true }
    }));
    setFillInInput('');
  };

  const handleTrueFalseSelect = (q, val) => {
    if (userAnswers[q.id]?.submitted) return;
    const isCorrect = val === q.correct_answer;
    setUserAnswers(prev => ({
      ...prev,
      [q.id]: { answer: val, isCorrect, submitted: true }
    }));
  };

  const handleResetQuiz = () => {
    setUserAnswers({});
    setCurrentQIndex(0);
    setFillInInput('');
  };

  // --- Summarizer Action ---
  const handleGenerateSummary = async (overrideLevel = null) => {
    const targets = summarySelectedFiles;
    if (targets.length === 0) {
      alert("Please upload or select at least one file from History to summarize.");
      return;
    }

    const levelToUse = overrideLevel || summaryDetailLevel;
    setSummaryLoading(true);
    try {
      const res = await fetch('/api/summarize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          selected_files: targets,
          detail_level: levelToUse,
          custom_focus: summaryCustomFocus.trim() || null,
        }),
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson.detail || `Summarization failed with code ${res.status}`);
      }
      const data = await res.json();
      setSummaryData(data);
      setTimeout(() => {
        document.getElementById('summary-output')?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } catch (err) {
      alert(`Failed to compile summary: ${err.message || 'Check uploaded files.'}`);
    } finally {
      setSummaryLoading(false);
    }
  };

  // Score stats
  const answeredCount = Object.keys(userAnswers).length;
  const correctCount = Object.values(userAnswers).filter(a => a.isCorrect).length;
  const scorePercent = answeredCount > 0 ? Math.round((correctCount / (quiz ? quiz.questions.length : 1)) * 100) : 0;

  // Active files helper for chips
  const activeQpFilenames = selectedFilePaths.map(p => p.split(/[\\/]/).pop());
  const activeQuizFilenames = quizSelectedFiles.map(p => p.split(/[\\/]/).pop());

  const navTabs = [
    { key: 'qp', label: 'QP Generator', Icon: FileText },
    { key: 'quiz', label: 'QuizTime', Icon: Brain },
    { key: 'summary', label: 'Summarizer', Icon: BookOpen },
    { key: 'image', label: 'Image Studio', Icon: ImageIcon },
    { key: 'video', label: 'Video Studio', Icon: VideoIcon, isNew: true },
    { key: 'tbd', label: 'TBD', Icon: Clock },
  ];

  return (
    <div className="min-h-screen relative overflow-x-clip text-burgundy-950 flex flex-col font-sans selection:bg-burgundy-700 selection:text-white">
      {/* Ambient Glassmorphism Backdrop Orbs */}
      <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-24 -left-24 w-96 h-96 rounded-full bg-burgundy-300/30 blur-3xl" />
        <div className="absolute top-1/4 -right-28 w-[28rem] h-[28rem] rounded-full bg-burgundy-500/15 blur-3xl" />
        <div className="absolute -bottom-28 left-1/3 w-[32rem] h-[32rem] rounded-full bg-rose-200/40 blur-3xl" />
      </div>

      {/* Top Header with Core Options + History Button */}
      <nav className="border-b border-burgundy-200/75 bg-white/70 backdrop-blur-xl shadow-[0_4px_24px_rgba(128,0,32,0.06)] sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between gap-3">
          {/* Brand */}
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-burgundy-700 to-burgundy-900 flex items-center justify-center font-bold text-white shadow-md shadow-burgundy-900/25 ring-1 ring-white/40">
              ED
            </div>
            <div>
              <span className="font-bold text-burgundy-950 tracking-tight text-base">ExamDetective</span>
              <span className="text-[10px] text-burgundy-700 font-mono font-semibold block -mt-0.5">
                Forensic Exam Suite
              </span>
            </div>
          </div>

          {/* Top Navigation Tabs */}
          <div className="flex items-center bg-burgundy-50/70 backdrop-blur-md p-1 rounded-xl border border-burgundy-200/75 space-x-1 overflow-x-auto">
            {navTabs.map(({ key, label, Icon, isNew }) => {
              const isActive = navMode === key;
              return (
                <button
                  key={key}
                  onClick={() => setNavMode(key)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition whitespace-nowrap ${
                    isActive
                      ? 'bg-gradient-to-r from-burgundy-700 to-burgundy-800 text-white shadow-md shadow-burgundy-800/25'
                      : 'text-burgundy-900/75 hover:text-burgundy-950 hover:bg-white/80'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{label}</span>
                  {isNew && (
                    <span
                      className={`px-1.5 py-0.2 text-[9px] rounded font-mono uppercase tracking-wide ${
                        isActive
                          ? 'bg-white/25 text-white'
                          : 'bg-burgundy-100 text-burgundy-800 border border-burgundy-200'
                      }`}
                    >
                      New
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {/* Right Header: Google AI Studio, History Button & Settings */}
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setShowAiStudioModal(true)}
              className={`text-xs font-semibold px-2.5 py-1.5 rounded-lg border transition flex items-center gap-1.5 shadow-sm backdrop-blur ${
                aiStudioStatus.connected
                  ? 'bg-emerald-50/90 hover:bg-emerald-100 text-emerald-800 border-emerald-200'
                  : 'bg-burgundy-50/90 hover:bg-burgundy-100 text-burgundy-800 border-burgundy-200'
              }`}
              title="Configure Google AI Studio API Key"
            >
              <KeyRound className="w-3.5 h-3.5" />
              <span className="hidden md:inline">
                {aiStudioStatus.connected ? 'AI Studio' : 'Connect AI Studio'}
              </span>
            </button>

            <button
              onClick={() => setShowHistoryModal(true)}
              className="text-xs font-semibold text-burgundy-900 hover:bg-burgundy-50 bg-white/80 backdrop-blur px-3 py-1.5 rounded-lg border border-burgundy-200 transition flex items-center gap-1.5 shadow-sm"
              title="View and manage uploaded files"
            >
              <History className="w-3.5 h-3.5 text-burgundy-700" />
              <span>History</span>
              {files.length > 0 && (
                <span className="ml-1 px-1.5 py-0.2 text-[10px] bg-burgundy-100 text-burgundy-800 rounded-full font-mono">
                  {files.length}
                </span>
              )}
            </button>

            {navMode === 'qp' && (
              <button
                onClick={() => setShowBlueprintModal(true)}
                className="text-xs font-medium text-burgundy-800 hover:bg-burgundy-50 bg-white/75 backdrop-blur p-1.5 rounded-lg border border-burgundy-200 transition hidden sm:flex items-center gap-1"
                title="Blueprint Schema"
              >
                <Settings className="w-3.5 h-3.5 text-burgundy-700" />
              </button>
            )}
          </div>
        </div>
      </nav>

      {/* Main Container */}
      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-8 space-y-8">

        {/* =========================================================================
            OPTION 1: QP GENERATOR
           ========================================================================= */}
        {navMode === 'qp' && (
          <div className="space-y-8">
            <section className="glass-panel rounded-2xl p-6 space-y-6">
              {/* Header with quick History trigger */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-burgundy-200/70">
                <div>
                  <h2 className="text-base font-bold text-burgundy-950 flex items-center gap-2">
                    <FileText className="w-4 h-4 text-burgundy-700" />
                    <span>Generate Predicted Question Paper</span>
                  </h2>
                  <p className="text-xs text-slate-600 mt-0.5">
                    Drop a previous year paper (.pdf, .dat, .md, .txt) to forecast the upcoming examination.
                  </p>
                </div>

                <button
                  onClick={() => setShowHistoryModal(true)}
                  className="text-xs text-burgundy-800 hover:bg-burgundy-50 font-medium flex items-center gap-1 self-start sm:self-auto bg-white/80 px-2.5 py-1.5 rounded-lg border border-burgundy-200 transition"
                >
                  <History className="w-3.5 h-3.5 text-burgundy-700" />
                  <span>Check History ({files.length})</span>
                </button>
              </div>

              {/* Drag & Drop Upload Zone */}
              <div
                onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOver(false);
                  if (e.dataTransfer.files?.length > 0) handleFileUpload(e.dataTransfer.files);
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
                    {uploading ? 'Processing uploaded paper...' : 'Drop past question papers here, or click to browse'}
                  </div>
                  <p className="text-[11px] text-slate-500">Supports .pdf, .dat, .md, and .txt files (multi-file upload)</p>
                  <input
                    type="file"
                    multiple
                    accept=".pdf,.pptx,.ppt,.docx,.dat,.md,.txt"
                    onChange={(e) => {
                      if (e.target.files?.length > 0) {
                        handleFileUpload(e.target.files);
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
                  <CheckCircle2 className={`w-4 h-4 shrink-0 ${selectedFilePaths.length > 0 ? 'text-burgundy-700' : 'text-slate-400'}`} />
                  {selectedFilePaths.length > 0 ? (
                    <div className="truncate text-slate-700">
                      <strong className="text-burgundy-950">{selectedFilePaths.length} paper{selectedFilePaths.length !== 1 ? 's' : ''} active:</strong>{' '}
                      <span className="font-mono text-burgundy-700 font-medium">
                        {activeQpFilenames.slice(0, 3).join(', ')}{activeQpFilenames.length > 3 ? ` (+${activeQpFilenames.length - 3} more)` : ''}
                      </span>
                    </div>
                  ) : (
                    <span className="text-slate-500">
                      No question paper selected. Drop a file above or pick from History.
                    </span>
                  )}
                </div>

                <button
                  onClick={() => setShowHistoryModal(true)}
                  className="text-xs text-burgundy-700 hover:text-burgundy-900 font-semibold shrink-0 ml-2"
                >
                  Change Selection
                </button>
              </div>

              {/* Subject Details & Action */}
              <div className="pt-2 border-t border-burgundy-200/70 space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold text-burgundy-900 mb-1">Subject Name</label>
                    <input
                      type="text"
                      placeholder="e.g. Basics of Civil Engineering and Engineering Mechanics"
                      value={subjectName}
                      onChange={(e) => setSubjectName(e.target.value)}
                      className="w-full glass-input rounded-xl px-3 py-1.5 text-xs font-medium"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-burgundy-900 mb-1">Course Code</label>
                    <input
                      type="text"
                      placeholder="e.g. CE134"
                      value={courseCode}
                      onChange={(e) => setCourseCode(e.target.value)}
                      className="w-full glass-input rounded-xl px-3 py-1.5 text-xs font-mono"
                    />
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
                  <div className="text-xs text-slate-600 flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-burgundy-700"></span>
                    <span>
                      <strong className="text-burgundy-950">Blueprint:</strong> 100 Marks • 5 Units • Q1-Q10 (Q1 or Q2, etc., 10M+10M each)
                    </span>
                    <button
                      onClick={() => setShowBlueprintModal(true)}
                      className="text-burgundy-700 hover:underline font-semibold"
                    >
                      Edit
                    </button>
                  </div>

                  <button
                    onClick={handleGenerate}
                    disabled={generating || selectedFilePaths.length === 0}
                    className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-gradient-to-r from-burgundy-700 to-burgundy-800 hover:from-burgundy-600 hover:to-burgundy-700 text-white text-xs font-bold rounded-xl shadow-lg shadow-burgundy-900/20 transition-all transform hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>{generating ? 'Forecasting & Generating Exam...' : 'Generate Question Paper'}</span>
                  </button>
                </div>
              </div>
            </section>

            {/* Generated Exam Result */}
            {exam && (
              <section id="exam-output" className="space-y-6">
                <div className="flex items-center justify-between border-b border-burgundy-200/70 pb-3 no-print">
                  <div className="flex space-x-2">
                    <button
                      onClick={() => setActiveTab('paper')}
                      className={`text-xs font-semibold px-3 py-1.5 rounded-lg transition ${
                        activeTab === 'paper'
                          ? 'bg-burgundy-700 text-white shadow-sm'
                          : 'text-burgundy-900/75 hover:text-burgundy-950 bg-white/60 border border-burgundy-200/60'
                      }`}
                    >
                      Question Paper (100 Marks)
                    </button>
                    <button
                      onClick={() => setActiveTab('solutions')}
                      className={`text-xs font-semibold px-3 py-1.5 rounded-lg transition ${
                        activeTab === 'solutions'
                          ? 'bg-burgundy-700 text-white shadow-sm'
                          : 'text-burgundy-900/75 hover:text-burgundy-950 bg-white/60 border border-burgundy-200/60'
                      }`}
                    >
                      Model Answers & 10M Rubrics
                    </button>
                  </div>

                  <div className="flex items-center space-x-2">
                    <button
                      onClick={handleCopyMarkdown}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white/80 hover:bg-burgundy-50 text-xs text-burgundy-900 font-medium rounded-lg border border-burgundy-200 transition"
                    >
                      {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                      <span>{copied ? 'Copied' : 'Copy'}</span>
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

                {/* Question Paper Sheet */}
                {activeTab === 'paper' && (
                  <div className="exam-sheet bg-white/95 backdrop-blur-lg text-slate-900 p-8 sm:p-12 rounded-2xl shadow-[0_12px_40px_rgba(128,0,32,0.08)] border border-burgundy-200 font-serif">
                    <div className="text-center pb-6 border-b-2 border-burgundy-900 font-sans">
                      <h1 className="text-xl sm:text-2xl font-bold uppercase tracking-tight text-burgundy-950">
                        B.Tech Degree Examination - 2026/2027
                      </h1>
                      <h2 className="text-sm font-semibold uppercase text-burgundy-800 mt-1">
                        Seventh Semester - Examination
                      </h2>
                      <h3 className="text-base font-bold text-slate-900 mt-2 font-serif">
                        {exam.blueprint.course_code} - {exam.blueprint.subject.toUpperCase()}
                      </h3>
                      <div className="flex justify-between items-center text-xs font-semibold mt-4 text-slate-800">
                        <span>Duration: {exam.blueprint.duration_hours} Hours</span>
                        <span>Max Marks: {exam.blueprint.total_marks}</span>
                      </div>
                    </div>

                    <div className="my-5 p-3.5 bg-burgundy-50/70 border border-burgundy-200 rounded-lg text-xs leading-relaxed font-sans text-slate-800">
                      <p className="font-bold uppercase tracking-wider mb-1 text-burgundy-900">Instructions to Candidates:</p>
                      <ol className="list-decimal list-inside space-y-1">
                        {exam.instructions.map((ins, i) => (
                          <li key={i}>{ins}</li>
                        ))}
                      </ol>
                    </div>

                    {/* 5 Units */}
                    <div className="space-y-6">
                      {exam.unit_pairs.map((pair) => (
                        <div key={pair.unit} className="pt-4 border-t border-burgundy-200">
                          <div className="text-center mb-4">
                            <span className="font-sans font-bold text-xs uppercase text-burgundy-800 bg-burgundy-50 px-3 py-0.5 rounded-full border border-burgundy-200">
                              MODULE / UNIT {pair.unit}
                            </span>
                          </div>

                          {/* Question First */}
                          <div className="space-y-3">
                            <div className="font-bold text-sm text-burgundy-950 font-sans">
                              Q{pair.question_first.q_num}:
                            </div>
                            <div className="space-y-2 pl-3">
                              {pair.question_first.sub_questions.map((sub) => (
                                <div key={sub.sub_id} className="flex items-start justify-between gap-4">
                                  <div className="text-sm leading-relaxed text-slate-800">
                                    <span className="font-bold mr-2">({sub.sub_id})</span>
                                    <span>{sub.text}</span>
                                  </div>
                                  <span className="font-bold text-sm text-burgundy-900 shrink-0 font-sans">
                                    [{sub.marks} Marks]
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>

                          {/* OR */}
                          <div className="my-4 flex items-center justify-center">
                            <div className="border-t border-burgundy-200 w-1/4"></div>
                            <span className="mx-3 font-sans font-bold text-xs uppercase text-burgundy-800 tracking-wider">
                              OR
                            </span>
                            <div className="border-t border-burgundy-200 w-1/4"></div>
                          </div>

                          {/* Question Second */}
                          <div className="space-y-3">
                            <div className="font-bold text-sm text-burgundy-950 font-sans">
                              Q{pair.question_second.q_num}:
                            </div>
                            <div className="space-y-2 pl-3">
                              {pair.question_second.sub_questions.map((sub) => (
                                <div key={sub.sub_id} className="flex items-start justify-between gap-4">
                                  <div className="text-sm leading-relaxed text-slate-800">
                                    <span className="font-bold mr-2">({sub.sub_id})</span>
                                    <span>{sub.text}</span>
                                  </div>
                                  <span className="font-bold text-sm text-burgundy-900 shrink-0 font-sans">
                                    [{sub.marks} Marks]
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="mt-8 pt-4 border-t border-burgundy-200 text-center text-xs text-slate-500 font-sans">
                      --- End of Question Paper ---
                    </div>
                  </div>
                )}

                {/* Solutions View */}
                {activeTab === 'solutions' && (
                  <div className="glass-panel rounded-2xl p-6 space-y-6">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-burgundy-200/70">
                      <h3 className="text-sm font-bold text-burgundy-950">Model Solutions & 10-Mark Rubrics</h3>
                      <div className="flex flex-wrap gap-1">
                        {Object.keys(exam.solutions || {}).map((ref) => (
                          <button
                            key={ref}
                            onClick={() => setSelectedSolutionKey(ref)}
                            className={`px-2 py-1 rounded text-xs font-mono font-medium transition ${
                              selectedSolutionKey === ref
                                ? 'bg-burgundy-700 text-white'
                                : 'bg-white/75 border border-burgundy-200 text-burgundy-900 hover:bg-burgundy-50'
                            }`}
                          >
                            {ref}
                          </button>
                        ))}
                      </div>
                    </div>

                    {exam.solutions[selectedSolutionKey] && (
                      <div className="space-y-4">
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-bold text-burgundy-700 font-mono">
                            {selectedSolutionKey} Evaluation Criteria
                          </span>
                          <span className="text-xs bg-burgundy-50 border border-burgundy-200 px-2.5 py-0.5 rounded text-burgundy-800 font-mono">
                            10 Marks Total
                          </span>
                        </div>

                        <div className="overflow-hidden rounded-xl border border-burgundy-200/80 glass-well">
                          <table className="w-full text-left text-xs">
                            <thead className="bg-burgundy-50/90 text-burgundy-950 font-semibold border-b border-burgundy-200">
                              <tr>
                                <th className="py-2 px-3">Evaluation Step</th>
                                <th className="py-2 px-3">Scoring Expectation</th>
                                <th className="py-2 px-3 text-right">Marks</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-burgundy-100 text-slate-700">
                              {exam.solutions[selectedSolutionKey].rubric?.map((r, i) => (
                                <tr key={i}>
                                  <td className="py-2 px-3 font-semibold text-burgundy-950">{r.step}</td>
                                  <td className="py-2 px-3 text-slate-600">{r.criteria}</td>
                                  <td className="py-2 px-3 text-right font-mono font-bold text-burgundy-700">+{r.marks}M</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>

                        <div className="p-4 glass-well rounded-xl text-xs text-slate-800 leading-relaxed whitespace-pre-line">
                          {exam.solutions[selectedSolutionKey].model_answer}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </section>
            )}
          </div>
        )}

        {/* =========================================================================
            OPTION 2: QUIZTIME (CLEAN WITH HISTORY)
           ========================================================================= */}
        {navMode === 'quiz' && (
          <div className="space-y-8">
            <section className="glass-panel rounded-2xl p-6 space-y-6">
              {/* Header with quick History trigger */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-burgundy-200/70">
                <div>
                  <h2 className="text-base font-bold text-burgundy-950 flex items-center gap-2">
                    <Brain className="w-4 h-4 text-burgundy-700" />
                    <span>Generate Interactive Study Quiz</span>
                  </h2>
                  <p className="text-xs text-slate-600 mt-0.5">
                    Upload notes or study materials. Question count is <strong className="text-burgundy-700">dynamically scaled</strong> purely by content density.
                  </p>
                </div>

                <button
                  onClick={() => setShowHistoryModal(true)}
                  className="text-xs text-burgundy-800 hover:bg-burgundy-50 font-medium flex items-center gap-1 self-start sm:self-auto bg-white/80 px-2.5 py-1.5 rounded-lg border border-burgundy-200 transition"
                >
                  <History className="w-3.5 h-3.5 text-burgundy-700" />
                  <span>Check History ({files.length})</span>
                </button>
              </div>

              {/* Upload Dropzone */}
              <div
                onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOver(false);
                  if (e.dataTransfer.files?.length > 0) handleFileUpload(e.dataTransfer.files);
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
                    {uploading ? 'Processing notes...' : 'Drop lecture notes, unit materials, or past papers here'}
                  </div>
                  <p className="text-[11px] text-slate-500">Supports .pdf, .pptx, .ppt, .docx, .dat, .md, and .txt files</p>
                  <input
                    type="file"
                    multiple
                    accept=".pdf,.pptx,.ppt,.docx,.dat,.md,.txt"
                    onChange={(e) => {
                      if (e.target.files?.length > 0) {
                        handleFileUpload(e.target.files);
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
                  <CheckCircle2 className={`w-4 h-4 shrink-0 ${quizSelectedFiles.length > 0 ? 'text-burgundy-700' : 'text-slate-400'}`} />
                  {quizSelectedFiles.length > 0 ? (
                    <div className="truncate text-slate-700">
                      <strong className="text-burgundy-950">{quizSelectedFiles.length} file{quizSelectedFiles.length !== 1 ? 's' : ''} active:</strong>{' '}
                      <span className="font-mono text-burgundy-700 font-medium">
                        {activeQuizFilenames.slice(0, 3).join(', ')}{activeQuizFilenames.length > 3 ? ` (+${activeQuizFilenames.length - 3} more)` : ''}
                      </span>
                    </div>
                  ) : (
                    <span className="text-slate-500">
                      No study material selected. Drop notes above or pick from History.
                    </span>
                  )}
                </div>

                <button
                  onClick={() => setShowHistoryModal(true)}
                  className="text-xs text-burgundy-700 hover:text-burgundy-900 font-semibold shrink-0 ml-2"
                >
                  Change Selection
                </button>
              </div>

              {/* Action Button & Dynamic Density notice */}
              <div className="pt-2 border-t border-burgundy-200/70 flex flex-col sm:flex-row items-center justify-between gap-4">
                <div className="text-xs text-slate-600 flex items-center gap-2">
                  <Zap className="w-4 h-4 text-burgundy-700 shrink-0" />
                  <span>
                    <strong className="text-burgundy-950">Rule:</strong> No fixed question counts. Quiz automatically sizes to match unit depth.
                  </span>
                </div>

                <button
                  onClick={handleGenerateQuiz}
                  disabled={quizLoading || quizSelectedFiles.length === 0}
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-gradient-to-r from-burgundy-700 to-burgundy-800 hover:from-burgundy-600 hover:to-burgundy-700 text-white text-xs font-bold rounded-xl shadow-lg shadow-burgundy-900/20 transition-all transform hover:-translate-y-0.5 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>{quizLoading ? 'Formulating Quiz...' : 'Start Quiz Time'}</span>
                </button>
              </div>
            </section>

            {/* Generated Quiz Container */}
            {quiz && (
              <section id="quiz-player" className="space-y-6">
                {/* Quiz Overview Header */}
                <div className="glass-panel rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold px-2 py-0.5 rounded bg-burgundy-100 text-burgundy-800 border border-burgundy-200 font-mono">
                        {quiz.quiz_id}
                      </span>
                      <h3 className="text-sm sm:text-base font-bold text-burgundy-950">
                        {quiz.title}
                      </h3>
                    </div>
                    <div className="flex flex-wrap items-center gap-3 mt-1.5 text-xs text-slate-600 font-mono">
                      <span>⚡ <strong className="text-burgundy-950">{quiz.total_questions} Questions</strong> Dynamically Generated</span>
                      <span>•</span>
                      <span>📖 {quiz.content_word_count.toLocaleString()} Words Scanned</span>
                      <span>•</span>
                      <span>🎯 Density: <strong className="text-burgundy-700">{quiz.concept_density}</strong></span>
                    </div>
                  </div>

                  {/* Mode toggles & Reset */}
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setQuizViewMode(quizViewMode === 'interactive' ? 'worksheet' : 'interactive')}
                      className="px-3 py-1.5 bg-white/80 hover:bg-burgundy-50 text-xs font-semibold text-burgundy-900 border border-burgundy-200 rounded-lg transition"
                    >
                      {quizViewMode === 'interactive' ? 'Switch to Worksheet' : 'Switch to Player'}
                    </button>
                    <button
                      onClick={handleResetQuiz}
                      title="Reset Quiz Answers"
                      className="p-1.5 bg-white/80 hover:bg-burgundy-50 text-burgundy-700 hover:text-burgundy-900 border border-burgundy-200 rounded-lg transition"
                    >
                      <RotateCcw className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Score Banner */}
                <div className="glass-card rounded-xl px-5 py-3 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-4 text-slate-700">
                    <span>
                      Answered: <strong className="text-burgundy-950">{answeredCount}</strong> / {quiz.questions.length}
                    </span>
                    <span>
                      Correct: <strong className="text-emerald-700">{correctCount}</strong>
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-slate-600">Score:</span>
                    <span className="text-sm font-bold font-mono text-burgundy-700">
                      {scorePercent}%
                    </span>
                  </div>
                </div>

                {/* INTERACTIVE MODE: One Question at a Time */}
                {quizViewMode === 'interactive' && (
                  <div className="glass-panel rounded-2xl p-6 sm:p-8 space-y-6">
                    {(() => {
                      const q = quiz.questions[currentQIndex];
                      if (!q) return null;
                      const userState = userAnswers[q.id];

                      return (
                        <div className="space-y-6">
                          {/* Progress bar & Question Header */}
                          <div className="space-y-2">
                            <div className="flex items-center justify-between text-xs">
                              <span className="font-semibold text-slate-600">
                                Question {currentQIndex + 1} of {quiz.questions.length}
                              </span>
                              <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider font-mono bg-burgundy-50 text-burgundy-800 border border-burgundy-200">
                                {q.type === 'mcq' ? 'Multiple Choice' : q.type === 'fill_in_blank' ? 'Fill in the Blank' : 'True / False'}
                              </span>
                            </div>

                            {/* Visual Progress Bar */}
                            <div className="w-full bg-burgundy-100 h-1.5 rounded-full overflow-hidden">
                              <div
                                className="bg-gradient-to-r from-burgundy-700 to-burgundy-500 h-full transition-all duration-300"
                                style={{ width: `${((currentQIndex + 1) / quiz.questions.length) * 100}%` }}
                              ></div>
                            </div>
                          </div>

                          {/* Question Prompt */}
                          <div className="space-y-1">
                            <span className="text-[11px] font-mono font-semibold text-burgundy-700">
                              Concept: {q.concept_tag}
                            </span>
                            <h4 className="text-base sm:text-lg font-semibold text-burgundy-950 leading-relaxed whitespace-pre-line">
                              {q.question}
                            </h4>
                          </div>

                          {/* 1. MCQ OPTIONS */}
                          {q.type === 'mcq' && (
                            <div className="space-y-2.5">
                              {q.options?.map((opt, idx) => {
                                const isSelected = userState?.answer === opt;
                                const isCorrect = opt.trim() === q.correct_answer.trim();

                                let optClasses = "p-4 rounded-xl border text-xs sm:text-sm transition text-left w-full flex items-start gap-3 ";
                                if (!userState?.submitted) {
                                  optClasses += "bg-white/65 border-burgundy-200/80 hover:border-burgundy-700 hover:bg-white text-burgundy-950 cursor-pointer";
                                } else if (isCorrect) {
                                  optClasses += "bg-emerald-50/90 border-emerald-500 text-emerald-900 font-semibold";
                                } else if (isSelected && !isCorrect) {
                                  optClasses += "bg-rose-50/90 border-rose-500 text-rose-900";
                                } else {
                                  optClasses += "bg-white/35 border-burgundy-100 text-slate-400 opacity-70";
                                }

                                return (
                                  <button
                                    key={idx}
                                    onClick={() => handleSelectMcq(q, opt)}
                                    disabled={userState?.submitted}
                                    className={optClasses}
                                  >
                                    <span className="w-5 h-5 rounded-full flex items-center justify-center font-bold text-xs bg-burgundy-100 text-burgundy-800 shrink-0 font-mono">
                                      {String.fromCharCode(65 + idx)}
                                    </span>
                                    <span className="flex-1">{opt}</span>
                                    {userState?.submitted && isCorrect && (
                                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                                    )}
                                    {userState?.submitted && isSelected && !isCorrect && (
                                      <XCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                                    )}
                                  </button>
                                );
                              })}
                            </div>
                          )}

                          {/* 2. FILL IN THE BLANK */}
                          {q.type === 'fill_in_blank' && (
                            <div className="space-y-3">
                              {!userState?.submitted ? (
                                <div className="flex gap-2">
                                  <input
                                    type="text"
                                    placeholder="Type the missing word or phrase..."
                                    value={fillInInput}
                                    onChange={(e) => setFillInInput(e.target.value)}
                                    onKeyDown={(e) => {
                                      if (e.key === 'Enter') handleFillInSubmit(q);
                                    }}
                                    className="flex-1 glass-input rounded-xl px-4 py-2.5 text-sm font-medium"
                                  />
                                  <button
                                    onClick={() => handleFillInSubmit(q)}
                                    disabled={!fillInInput.trim()}
                                    className="px-5 py-2.5 bg-burgundy-700 hover:bg-burgundy-800 text-white text-xs font-bold rounded-xl shadow transition disabled:opacity-40"
                                  >
                                    Check
                                  </button>
                                </div>
                              ) : (
                                <div className={`p-4 rounded-xl border flex items-center justify-between text-xs sm:text-sm ${
                                  userState.isCorrect
                                    ? 'bg-emerald-50/90 border-emerald-500 text-emerald-900'
                                    : 'bg-rose-50/90 border-rose-500 text-rose-900'
                                }`}>
                                  <div>
                                    <span className="text-slate-600 mr-2">Your Answer:</span>
                                    <strong className="underline">{userState.answer}</strong>
                                    {!userState.isCorrect && (
                                      <span className="block mt-1 text-slate-700">
                                        Correct Term: <strong className="text-emerald-700">{q.correct_answer}</strong>
                                      </span>
                                    )}
                                  </div>
                                  {userState.isCorrect ? (
                                    <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                                  ) : (
                                    <XCircle className="w-5 h-5 text-rose-600 shrink-0" />
                                  )}
                                </div>
                              )}
                            </div>
                          )}

                          {/* 3. TRUE / FALSE */}
                          {q.type === 'true_false' && (
                            <div className="grid grid-cols-2 gap-3">
                              {['True', 'False'].map((val) => {
                                const isSelected = userState?.answer === val;
                                const isCorrect = val === q.correct_answer;

                                let tfClasses = "py-3.5 px-4 rounded-xl border text-sm font-semibold transition text-center flex items-center justify-center gap-2 ";
                                if (!userState?.submitted) {
                                  tfClasses += "bg-white/65 border-burgundy-200/80 hover:border-burgundy-700 hover:bg-white text-burgundy-950 cursor-pointer";
                                } else if (isCorrect) {
                                  tfClasses += "bg-emerald-50/90 border-emerald-500 text-emerald-900";
                                } else if (isSelected && !isCorrect) {
                                  tfClasses += "bg-rose-50/90 border-rose-500 text-rose-900";
                                } else {
                                  tfClasses += "bg-white/35 border-burgundy-100 text-slate-400 opacity-70";
                                }

                                return (
                                  <button
                                    key={val}
                                    onClick={() => handleTrueFalseSelect(q, val)}
                                    disabled={userState?.submitted}
                                    className={tfClasses}
                                  >
                                    <span>{val}</span>
                                    {userState?.submitted && isCorrect && (
                                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                                    )}
                                  </button>
                                );
                              })}
                            </div>
                          )}

                          {/* Explanation Box (Revealed after submitting) */}
                          {userState?.submitted && (
                            <div className="p-4 rounded-xl glass-well text-xs space-y-1.5 animate-fadeIn">
                              <div className="flex items-center gap-1.5 font-bold text-burgundy-900">
                                <Lightbulb className="w-4 h-4 text-amber-600" />
                                <span>Note Explanation:</span>
                              </div>
                              <p className="text-slate-700 leading-relaxed pl-5">
                                {q.explanation}
                              </p>
                            </div>
                          )}

                          {/* Navigation Buttons: Previous / Next */}
                          <div className="flex items-center justify-between pt-4 border-t border-burgundy-200/70">
                            <button
                              onClick={() => {
                                setCurrentQIndex(prev => Math.max(0, prev - 1));
                                setFillInInput('');
                              }}
                              disabled={currentQIndex === 0}
                              className="inline-flex items-center gap-1.5 px-4 py-2 bg-white/80 hover:bg-burgundy-50 text-xs font-semibold text-burgundy-900 border border-burgundy-200 rounded-xl transition disabled:opacity-35 disabled:cursor-not-allowed"
                            >
                              <ArrowLeft className="w-3.5 h-3.5" />
                              <span>Previous</span>
                            </button>

                            {/* Quick Jump Badges */}
                            <div className="hidden sm:flex items-center gap-1 overflow-x-auto px-2 max-w-xs">
                              {quiz.questions.map((item, idx) => {
                                const st = userAnswers[item.id];
                                let badgeColor = "bg-white/75 text-slate-600 border border-burgundy-200";
                                if (st?.submitted) {
                                  badgeColor = st.isCorrect
                                    ? "bg-emerald-100 text-emerald-800 border border-emerald-300"
                                    : "bg-rose-100 text-rose-800 border border-rose-300";
                                }
                                if (idx === currentQIndex) {
                                  badgeColor += " ring-2 ring-burgundy-700";
                                }

                                return (
                                  <button
                                    key={item.id}
                                    onClick={() => {
                                      setCurrentQIndex(idx);
                                      setFillInInput('');
                                    }}
                                    className={`w-6 h-6 rounded text-[10px] font-mono font-bold flex items-center justify-center shrink-0 ${badgeColor}`}
                                  >
                                    {idx + 1}
                                  </button>
                                );
                              })}
                            </div>

                            <button
                              onClick={() => {
                                setCurrentQIndex(prev => Math.min(quiz.questions.length - 1, prev + 1));
                                setFillInInput('');
                              }}
                              disabled={currentQIndex === quiz.questions.length - 1}
                              className="inline-flex items-center gap-1.5 px-4 py-2 bg-burgundy-700 hover:bg-burgundy-800 text-xs font-bold text-white rounded-xl shadow transition disabled:opacity-35 disabled:cursor-not-allowed"
                            >
                              <span>Next Question</span>
                              <ArrowRight className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      );
                    })()}
                  </div>
                )}

                {/* WORKSHEET MODE: All Questions in one page */}
                {quizViewMode === 'worksheet' && (
                  <div className="space-y-4">
                    {quiz.questions.map((q, idx) => {
                      const userState = userAnswers[q.id];

                      return (
                        <div key={q.id} className="glass-panel rounded-2xl p-5 space-y-4">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <span className="text-[10px] uppercase font-bold font-mono px-2 py-0.5 rounded bg-burgundy-100 text-burgundy-800 border border-burgundy-200">
                                Q{idx + 1} • {q.concept_tag}
                              </span>
                              <h4 className="text-sm font-semibold text-burgundy-950 mt-2 leading-relaxed whitespace-pre-line">
                                {q.question}
                              </h4>
                            </div>
                            <span className="text-[10px] font-mono text-slate-500 uppercase shrink-0">
                              {q.type}
                            </span>
                          </div>

                          {/* Options */}
                          {q.type === 'mcq' && (
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                              {q.options?.map((opt, oIdx) => {
                                const isSelected = userState?.answer === opt;
                                const isCorrect = opt.trim() === q.correct_answer.trim();

                                let btnClasses = "p-3 rounded-xl border text-xs text-left transition flex items-start gap-2 ";
                                if (!userState?.submitted) {
                                  btnClasses += "bg-white/65 border-burgundy-200 hover:border-burgundy-700 text-burgundy-950";
                                } else if (isCorrect) {
                                  btnClasses += "bg-emerald-50/90 border-emerald-500 text-emerald-900 font-semibold";
                                } else if (isSelected) {
                                  btnClasses += "bg-rose-50/90 border-rose-500 text-rose-900";
                                } else {
                                  btnClasses += "bg-white/35 border-burgundy-100 text-slate-400 opacity-70";
                                }

                                return (
                                  <button
                                    key={oIdx}
                                    onClick={() => handleSelectMcq(q, opt)}
                                    disabled={userState?.submitted}
                                    className={btnClasses}
                                  >
                                    <span className="w-4 h-4 rounded-full bg-burgundy-100 text-burgundy-800 flex items-center justify-center font-bold text-[10px] shrink-0">
                                      {String.fromCharCode(65 + oIdx)}
                                    </span>
                                    <span>{opt}</span>
                                  </button>
                                );
                              })}
                            </div>
                          )}

                          {q.type === 'fill_in_blank' && (
                            <div className="text-xs">
                              {!userState?.submitted ? (
                                <div className="flex gap-2 max-w-md">
                                  <input
                                    type="text"
                                    placeholder="Type answer..."
                                    onKeyDown={(e) => {
                                      if (e.key === 'Enter') {
                                        const cleanUser = e.target.value.trim().toLowerCase();
                                        const cleanTarget = q.correct_answer.trim().toLowerCase();
                                        const isCorrect = cleanUser === cleanTarget || cleanTarget.includes(cleanUser);
                                        setUserAnswers(prev => ({
                                          ...prev,
                                          [q.id]: { answer: e.target.value.trim(), isCorrect, submitted: true }
                                        }));
                                      }
                                    }}
                                    className="flex-1 glass-input rounded-lg px-3 py-1.5 text-xs"
                                  />
                                  <span className="text-slate-500 text-[11px] self-center">Press Enter</span>
                                </div>
                              ) : (
                                <div className="text-xs">
                                  <span className="text-slate-600">Answer: </span>
                                  <strong className={userState.isCorrect ? "text-emerald-700" : "text-rose-700"}>
                                    {userState.answer}
                                  </strong>
                                  {!userState.isCorrect && (
                                    <span className="text-slate-700 ml-2">
                                      (Expected: <strong className="text-emerald-700">{q.correct_answer}</strong>)
                                    </span>
                                  )}
                                </div>
                              )}
                            </div>
                          )}

                          {q.type === 'true_false' && (
                            <div className="flex gap-2">
                              {['True', 'False'].map((val) => (
                                <button
                                  key={val}
                                  onClick={() => handleTrueFalseSelect(q, val)}
                                  disabled={userState?.submitted}
                                  className={`px-4 py-1.5 rounded-lg border text-xs font-semibold ${
                                    !userState?.submitted
                                      ? 'bg-white/65 border-burgundy-200 text-burgundy-900 hover:border-burgundy-700'
                                      : val === q.correct_answer
                                      ? 'bg-emerald-50 border-emerald-500 text-emerald-800'
                                      : userState.answer === val
                                      ? 'bg-rose-50 border-rose-500 text-rose-800'
                                      : 'opacity-45 border-burgundy-100 text-slate-400'
                                  }`}
                                >
                                  {val}
                                </button>
                              ))}
                            </div>
                          )}

                          {/* Notes explanation */}
                          {userState?.submitted && (
                            <div className="p-3 glass-well rounded-xl text-[11px] text-slate-700">
                              <strong className="text-burgundy-900">Explanation: </strong> {q.explanation}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>
            )}
          </div>
        )}

        {/* =========================================================================
            OPTION 3: MULTI-FILE SUMMARIZER
           ========================================================================= */}
        {navMode === 'summary' && (
          <SummarizerView
            filesCount={files.length}
            selectedFiles={summarySelectedFiles}
            uploading={uploading}
            dragOver={dragOver}
            setDragOver={setDragOver}
            onFilesUpload={handleFileUpload}
            onOpenHistory={() => setShowHistoryModal(true)}
            detailLevel={summaryDetailLevel}
            setDetailLevel={setSummaryDetailLevel}
            customFocus={summaryCustomFocus}
            setCustomFocus={setSummaryCustomFocus}
            loading={summaryLoading}
            summary={summaryData}
            onGenerateSummary={handleGenerateSummary}
          />
        )}

        {/* =========================================================================
            OPTION 4: IMAGE STUDIO (STUDY-LINKED & ANY-PROMPT IMAGE GENERATOR)
           ========================================================================= */}
        {navMode === 'image' && (
          <ImageGeneratorView
            filesCount={files.length}
            selectedFiles={imageSelectedFiles}
            uploading={uploading}
            onFilesUpload={handleFileUpload}
            onOpenHistory={() => setShowHistoryModal(true)}
            aiStudioConnected={aiStudioStatus.connected}
            onOpenAiStudio={() => setShowAiStudioModal(true)}
          />
        )}

        {/* =========================================================================
            OPTION 5: VIDEO STUDIO (STUDY-LINKED & ANY-PROMPT VIDEO + AUDIO GENERATOR)
           ========================================================================= */}
        {navMode === 'video' && (
          <VideoGeneratorView
            filesCount={files.length}
            selectedFiles={videoSelectedFiles}
            uploading={uploading}
            onFilesUpload={handleFileUpload}
            onOpenHistory={() => setShowHistoryModal(true)}
            aiStudioConnected={aiStudioStatus.connected}
            onOpenAiStudio={() => setShowAiStudioModal(true)}
          />
        )}

        {/* =========================================================================
            OPTION 6: TBD (TO BE DEFINED / COMING SOON ROADMAP)
           ========================================================================= */}
        {navMode === 'tbd' && (
          <section className="glass-panel rounded-2xl p-8 sm:p-12 space-y-8 text-center">
            <div className="max-w-md mx-auto space-y-3">
              <div className="w-12 h-12 rounded-2xl bg-burgundy-100/80 border border-burgundy-200 text-burgundy-700 mx-auto flex items-center justify-center">
                <Clock className="w-6 h-6" />
              </div>
              <h2 className="text-xl font-bold text-burgundy-950 tracking-tight">
                Module In Development (TBD)
              </h2>
              <p className="text-xs text-slate-600 leading-relaxed">
                We're designing autonomous academic evaluation modules to expand ExamDetective beyond generation into real-time grading and curriculum analytics.
              </p>
            </div>

            {/* Teaser feature cards */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-left">
              {[
                {
                  Icon: BookCheck,
                  title: 'Handwritten Answer Evaluator',
                  desc: 'Scan and grade handwritten exam answer sheets directly against the 10-mark rubrics with step-wise score breakdowns.',
                  tag: 'Under Research',
                },
                {
                  Icon: Compass,
                  title: 'Syllabus Coverage Radar',
                  desc: 'Cross-verify uploaded question papers against syllabus units to spot blind spots and unasked topics.',
                  tag: 'Prototyping',
                },
                {
                  Icon: Cpu,
                  title: 'Interactive Viva Defense',
                  desc: 'AI viva examiner that probes student knowledge on tricky topics and provides oral defense feedback.',
                  tag: 'Concept',
                },
              ].map(({ Icon, title, desc, tag }) => (
                <div key={title} className="glass-card rounded-xl p-5 space-y-2">
                  <div className="p-2 bg-burgundy-100/80 text-burgundy-700 border border-burgundy-200/80 rounded-lg w-fit">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h4 className="text-xs font-bold text-burgundy-950">{title}</h4>
                  <p className="text-[11px] text-slate-600 leading-relaxed">{desc}</p>
                  <span className="text-[9px] uppercase font-mono px-2 py-0.5 rounded bg-burgundy-50 text-burgundy-800 border border-burgundy-200 inline-block font-semibold">
                    {tag}
                  </span>
                </div>
              ))}
            </div>

            <div className="pt-4 border-t border-burgundy-200/70 flex items-center justify-center gap-2 text-xs text-slate-500">
              <ShieldAlert className="w-4 h-4 text-burgundy-700" />
              <span>Offline & local execution only • Open-source execution workflow</span>
            </div>
          </section>
        )}
      </main>

      {/* =========================================================================
          HISTORY MODAL (View, Select, Delete past uploaded files)
         ========================================================================= */}
      {showHistoryModal && (
        <div className="fixed inset-0 bg-burgundy-950/35 backdrop-blur-md z-50 flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-white/88 backdrop-blur-2xl border border-white/80 ring-1 ring-burgundy-200/75 rounded-2xl max-w-2xl w-full p-6 shadow-2xl space-y-5 max-h-[85vh] flex flex-col">
            {/* Modal Header */}
            <div className="flex justify-between items-center pb-3 border-b border-burgundy-200/70 shrink-0">
              <div className="flex items-center gap-2.5">
                <div className="p-2 bg-burgundy-100 border border-burgundy-200 rounded-xl text-burgundy-700">
                  <History className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-burgundy-950">File History & Library</h3>
                  <p className="text-xs text-slate-600">
                    Past papers and notes stored locally. Select files to use in <strong className="text-burgundy-800">{activeFileMode.label}</strong>.
                  </p>
                </div>
              </div>
              <button
                onClick={() => setShowHistoryModal(false)}
                className="text-slate-500 hover:text-burgundy-900 p-1 rounded-lg text-sm transition"
              >
                ✕
              </button>
            </div>

            {/* Quick Actions / Counter */}
            <div className="flex items-center justify-between text-xs text-slate-600 shrink-0 px-1">
              <span>{files.length} file{files.length !== 1 ? 's' : ''} available in storage</span>
              {files.length > 0 && (
                <button
                  onClick={toggleActiveSelectAll}
                  className="text-burgundy-700 hover:text-burgundy-900 font-semibold"
                >
                  {activeFileMode.selected.length === files.length ? 'Deselect All' : 'Select All'}
                </button>
              )}
            </div>

            {/* Scrollable File List */}
            <div className="flex-1 overflow-y-auto space-y-2 pr-1 custom-scrollbar">
              {files.length > 0 ? (
                files.map((file) => {
                  const isChecked = activeFileMode.selected.includes(file.path);

                  const ext = file.extension.replace('.', '');
                  const badgeColor = ext === 'dat'
                    ? 'bg-amber-50 text-amber-800 border-amber-200'
                    : ext === 'pdf'
                    ? 'bg-burgundy-50 text-burgundy-800 border-burgundy-200'
                    : (ext === 'pptx' || ext === 'ppt')
                    ? 'bg-orange-50 text-orange-800 border-orange-200'
                    : ext === 'docx'
                    ? 'bg-indigo-50 text-indigo-800 border-indigo-200'
                    : 'bg-slate-100 text-slate-700 border-slate-200';

                  return (
                    <div
                      key={file.path}
                      onClick={() => toggleActiveFile(file.path)}
                      className={`cursor-pointer p-3.5 rounded-xl border flex items-center justify-between transition group ${
                        isChecked
                          ? activeFileMode.checkedCard
                          : 'bg-white/60 border-burgundy-200/70 text-slate-700 hover:border-burgundy-400 hover:bg-white'
                      }`}
                    >
                      <div className="flex items-center space-x-3 overflow-hidden">
                        {isChecked ? (
                          <CheckSquare className={`w-4 h-4 shrink-0 ${activeFileMode.checkboxColor}`} />
                        ) : (
                          <Square className="w-4 h-4 text-slate-400 shrink-0" />
                        )}
                        <div className="truncate">
                          <div className="flex items-center gap-1.5">
                            <span className="text-xs font-semibold text-burgundy-950 font-mono truncate">
                              {file.filename}
                            </span>
                            <span className={`text-[10px] uppercase font-bold px-1.5 rounded border shrink-0 ${badgeColor}`}>
                              {ext}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-500 mt-0.5">
                            {file.size_kb} KB • {file.detected_subject || 'Document'} {file.detected_year !== 'Unknown' && file.detected_year !== 'Study Material' ? `• Year ${file.detected_year}` : ''}
                          </div>
                        </div>
                      </div>

                      <button
                        onClick={(e) => handleDeleteFile(file.filename, e)}
                        title="Delete permanently"
                        className="text-slate-400 hover:text-rose-700 p-1.5 rounded-lg transition shrink-0 hover:bg-rose-50"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  );
                })
              ) : (
                <div className="text-center py-12 text-xs text-slate-500">
                  No files in history yet. Upload question papers or lecture notes to store them.
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="flex items-center justify-between pt-3 border-t border-burgundy-200/70 shrink-0">
              <span className="text-xs text-slate-600 font-mono">
                {activeFileMode.selected.length} file(s) selected
              </span>
              <button
                onClick={() => setShowHistoryModal(false)}
                className={`px-5 py-2 text-xs font-bold text-white rounded-xl shadow transition ${activeFileMode.buttonBg}`}
              >
                Apply & Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Blueprint Modal (Used in QP Generator) */}
      {showBlueprintModal && (
        <div className="fixed inset-0 bg-burgundy-950/35 backdrop-blur-md z-50 flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-white/88 backdrop-blur-2xl border border-white/80 ring-1 ring-burgundy-200/75 rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-5">
            <div className="flex justify-between items-center pb-3 border-b border-burgundy-200/70">
              <h3 className="text-base font-bold text-burgundy-950">Exam Blueprint & Rules</h3>
              <button
                onClick={() => setShowBlueprintModal(false)}
                className="text-slate-500 hover:text-burgundy-900 text-sm"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div className="p-3 glass-well rounded-xl space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-slate-600">Total Marks:</span>
                  <span className="font-bold text-burgundy-950">{blueprint.total_marks} Marks</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Duration:</span>
                  <span className="font-bold text-burgundy-950">{blueprint.duration_hours || 3} Hours</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Module Structure:</span>
                  <span className="font-bold text-burgundy-950">5 Units (20M each)</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Question Format:</span>
                  <span className="font-bold text-burgundy-700">Q1-Q10 (a/b 10M each)</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-600">Choice Rule:</span>
                  <span className="font-bold text-slate-700">Pick Q1 or Q2, Q3 or Q4, etc.</span>
                </div>
              </div>

              <div>
                <label className="block text-burgundy-900 font-semibold mb-1">Target Difficulty</label>
                <select
                  value={blueprint.difficulty}
                  onChange={(e) => setBlueprint({ ...blueprint, difficulty: e.target.value })}
                  className="w-full glass-input rounded-xl p-2 text-xs font-medium"
                >
                  <option value="Foundational">Foundational</option>
                  <option value="Standard">Standard (Realistic University Exam)</option>
                  <option value="Challenging">Challenging</option>
                </select>
              </div>
            </div>

            <div className="flex justify-end space-x-2 pt-2">
              <button
                onClick={() => setShowBlueprintModal(false)}
                className="px-4 py-2 bg-white/80 hover:bg-burgundy-50 border border-burgundy-200 text-xs font-semibold text-burgundy-900 rounded-xl transition"
              >
                Close
              </button>
              <button
                onClick={() => {
                  setShowBlueprintModal(false);
                  handleGenerate();
                }}
                className="px-4 py-2 bg-burgundy-700 hover:bg-burgundy-800 text-xs font-bold text-white rounded-xl shadow transition"
              >
                Apply & Generate
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Google AI Studio Configuration Modal */}
      {showAiStudioModal && (
        <div className="fixed inset-0 bg-burgundy-950/35 backdrop-blur-md z-50 flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-white/90 backdrop-blur-2xl border border-white/80 ring-1 ring-burgundy-200/75 rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-5">
            <div className="flex justify-between items-center pb-3 border-b border-burgundy-200/70">
              <div className="flex items-center gap-2.5">
                <div className="p-2 bg-burgundy-100 border border-burgundy-200 rounded-xl text-burgundy-700">
                  <KeyRound className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-burgundy-950">Google AI Studio</h3>
                  <p className="text-[11px] text-slate-600">Powers study concept scripting, Gemini Image, Veo &amp; TTS</p>
                </div>
              </div>
              <button
                onClick={() => {
                  setAiStudioError('');
                  setShowAiStudioModal(false);
                }}
                className="text-slate-500 hover:text-burgundy-900 text-sm"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSaveAiStudioKey} className="space-y-4 text-xs">
              <div className="p-3 glass-well rounded-xl space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">Status:</span>
                  <span
                    className={`font-bold px-2 py-0.5 rounded-full text-[10px] uppercase ${
                      aiStudioStatus.connected
                        ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                        : 'bg-burgundy-50 text-burgundy-800 border border-burgundy-200'
                    }`}
                  >
                    {aiStudioStatus.connected ? `Connected (${aiStudioStatus.key_preview})` : 'Not Connected'}
                  </span>
                </div>
                <div className="flex justify-between text-[11px] text-slate-500 font-mono">
                  <span>Text / Image:</span>
                  <span className="text-burgundy-900">{aiStudioStatus.text_model} • {aiStudioStatus.image_model}</span>
                </div>
                <div className="flex justify-between text-[11px] text-slate-500 font-mono">
                  <span>Video / TTS:</span>
                  <span className="text-burgundy-900">{aiStudioStatus.video_model} • {aiStudioStatus.tts_model}</span>
                </div>
              </div>

              <div>
                <label className="block text-burgundy-900 font-semibold mb-1">
                  Google AI Studio API Key (saved to .env)
                </label>
                <input
                  type="password"
                  value={geminiKeyInput}
                  onChange={(e) => setGeminiKeyInput(e.target.value)}
                  placeholder="AIzaSy... (get free key at aistudio.google.com/apikey)"
                  className="w-full glass-input rounded-xl px-3 py-2 text-xs font-mono"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Leave blank and click Save to disconnect, or edit <code className="text-burgundy-800">.env</code> directly.
                </p>
              </div>

              {aiStudioError && (
                <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-300 text-rose-900 text-xs">
                  {aiStudioError}
                </div>
              )}

              <div className="flex justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={() => {
                    setAiStudioError('');
                    setShowAiStudioModal(false);
                  }}
                  className="px-4 py-2 bg-white/80 hover:bg-burgundy-50 border border-burgundy-200 text-xs font-semibold text-burgundy-900 rounded-xl transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingAiStudioKey}
                  className="px-4 py-2 bg-burgundy-700 hover:bg-burgundy-800 text-xs font-bold text-white rounded-xl shadow transition disabled:opacity-50"
                >
                  {savingAiStudioKey ? 'Verifying...' : 'Verify & Save Key'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
