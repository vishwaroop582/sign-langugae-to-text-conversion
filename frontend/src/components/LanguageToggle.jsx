import { useState, useEffect } from "react";
import { Languages, ChevronDown, Info } from "lucide-react";

/**
 * Language toggle component for ASL/BSL selection
 */
function LanguageToggle({
  currentLanguage = "ASL",
  onLanguageChange,
  supportedGestures = null,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [showGestures, setShowGestures] = useState(false);

  const languages = [
    {
      code: "ASL",
      name: "American Sign Language",
      flag: "🇺🇸",
      description: "One-handed fingerspelling alphabet",
    },
    {
      code: "BSL",
      name: "British Sign Language",
      flag: "🇬🇧",
      description: "Two-handed fingerspelling (Phase 2)",
    },
  ];

  const currentLang =
    languages.find((l) => l.code === currentLanguage) || languages[0];

  const handleSelect = (code) => {
    onLanguageChange?.(code);
    setIsOpen(false);
  };

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (!e.target.closest(".language-toggle")) {
        setIsOpen(false);
      }
    };

    document.addEventListener("click", handleClickOutside);
    return () => document.removeEventListener("click", handleClickOutside);
  }, []);

  // Get gestures for current language
  const gestures = supportedGestures?.[currentLanguage] || {
    alphabet: "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split(""),
    words: ["Hello", "Thank You", "Yes", "No", "Please"],
    numbers: ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
  };

  return (
    <div className="space-y-3">
      {/* Toggle Button */}
      <div className="language-toggle relative">
        <button
          onClick={() => setIsOpen(!isOpen)}
          className="btn btn-outline w-full justify-between"
          aria-expanded={isOpen}
          aria-haspopup="listbox"
        >
          <div className="flex items-center gap-3">
            <Languages className="w-5 h-5 text-primary" />
            <div className="text-left">
              <div className="flex items-center gap-2">
                <span className="text-lg">{currentLang.flag}</span>
                <span className="font-medium">{currentLang.code}</span>
              </div>
              <p className="text-xs opacity-70">{currentLang.name}</p>
            </div>
          </div>
          <ChevronDown
            className={`w-5 h-5 transition-transform ${isOpen ? "rotate-180" : ""}`}
          />
        </button>

        {/* Dropdown */}
        {isOpen && (
          <div className="absolute top-full left-0 right-0 mt-2 bg-base-100 border border-base-300 rounded-xl shadow-xl z-10 overflow-hidden">
            <ul role="listbox" aria-label="Select language">
              {languages.map((lang) => (
                <li key={lang.code}>
                  <button
                    onClick={() => handleSelect(lang.code)}
                    className={`flex items-center gap-3 w-full px-4 py-3 text-left hover:bg-base-200 transition-colors ${
                      lang.code === currentLanguage ? "bg-primary/10" : ""
                    }`}
                    role="option"
                    aria-selected={lang.code === currentLanguage}
                  >
                    <span className="text-xl">{lang.flag}</span>
                    <div className="flex-1">
                      <div className="font-medium">{lang.code}</div>
                      <p className="text-xs opacity-70">{lang.description}</p>
                    </div>
                    {lang.code === currentLanguage && (
                      <span className="badge badge-primary badge-sm">
                        Active
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Supported Gestures */}
      <button
        onClick={() => setShowGestures(!showGestures)}
        className="btn btn-ghost btn-sm justify-start"
      >
        <Info className="w-4 h-4" />
        <span>{showGestures ? "Hide" : "Show"} supported gestures</span>
      </button>

      {showGestures && (
        <div className="bg-base-100 rounded-xl p-4 space-y-3 border border-base-300">
          {/* Alphabet */}
          <div>
            <h4 className="text-xs font-medium opacity-70 mb-2">Alphabet</h4>
            <div className="flex flex-wrap gap-1">
              {gestures.alphabet.map((letter) => (
                <span
                  key={letter}
                  className="w-7 h-7 flex items-center justify-center bg-base-200 rounded text-sm font-medium"
                >
                  {letter}
                </span>
              ))}
            </div>
          </div>

          {/* Numbers */}
          <div>
            <h4 className="text-xs font-medium opacity-70 mb-2">Numbers</h4>
            <div className="flex flex-wrap gap-1">
              {gestures.numbers.map((num) => (
                <span
                  key={num}
                  className="w-7 h-7 flex items-center justify-center bg-base-200 rounded text-sm font-medium"
                >
                  {num}
                </span>
              ))}
            </div>
          </div>

          {/* Words */}
          <div>
            <h4 className="text-xs font-medium opacity-70 mb-2">
              Common Words
            </h4>
            <div className="flex flex-wrap gap-1">
              {gestures.words.map((word) => (
                <span key={word} className="badge badge-outline">
                  {word}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default LanguageToggle;
