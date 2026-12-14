import { useState, useMemo } from "react";
import { History, Trash2, ChevronDown, ChevronUp, Clock } from "lucide-react";

/**
 * History panel showing previously detected signs
 */
function HistoryPanel({ history = [], onClear, loading = false }) {
  const [isExpanded, setIsExpanded] = useState(true);
  const [filter, setFilter] = useState("all"); // 'all', 'words', 'letters'

  // Filter and group history
  const groupedHistory = useMemo(() => {
    let filtered = history;

    if (filter === "words") {
      filtered = history.filter((h) => h.gesture?.length > 1);
    } else if (filter === "letters") {
      filtered = history.filter((h) => h.gesture?.length === 1);
    }

    // Group by session or time (last hour, today, earlier)
    const now = new Date();
    const groups = {
      recent: [],
      today: [],
      earlier: [],
    };

    filtered.forEach((item) => {
      const itemDate = new Date(item.timestamp);
      const hourAgo = new Date(now - 60 * 60 * 1000);
      const startOfDay = new Date(now.setHours(0, 0, 0, 0));

      if (itemDate >= hourAgo) {
        groups.recent.push(item);
      } else if (itemDate >= startOfDay) {
        groups.today.push(item);
      } else {
        groups.earlier.push(item);
      }
    });

    return groups;
  }, [history, filter]);

  // Format timestamp
  const formatTime = (timestamp) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  };

  // Get confidence badge color
  const getConfidenceBadge = (confidence) => {
    if (confidence >= 0.8) return "badge badge-success badge-outline";
    if (confidence >= 0.6) return "badge badge-warning badge-outline";
    return "badge badge-error badge-outline";
  };

  return (
    <div className="card bg-base-200 shadow-sm overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="flex items-center justify-between w-full px-4 py-3 bg-base-200 hover:bg-base-300 transition-colors"
      >
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-primary" />
          <span className="font-medium">Detection History</span>
          <span className="badge badge-outline badge-sm">{history.length}</span>
        </div>
        {isExpanded ? (
          <ChevronUp className="w-5 h-5 text-gray-400" />
        ) : (
          <ChevronDown className="w-5 h-5 text-gray-400" />
        )}
      </button>

      {isExpanded && (
        <div className="p-4">
          {/* Filter tabs */}
          <div className="flex items-center gap-2 mb-4">
            {["all", "words", "letters"].map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`btn btn-xs capitalize ${
                  filter === f ? "btn-primary" : "btn-ghost"
                }`}
              >
                {f}
              </button>
            ))}

            {history.length > 0 && (
              <button
                onClick={onClear}
                className="btn btn-ghost btn-xs text-error ml-auto"
                aria-label="Clear history"
              >
                <Trash2 className="w-4 h-4" />
                Clear
              </button>
            )}
          </div>

          {/* History list */}
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <span className="loading loading-spinner loading-md" />
            </div>
          ) : history.length === 0 ? (
            <div className="text-center py-8">
              <Clock className="w-12 h-12 opacity-40 mx-auto mb-2" />
              <p className="opacity-70">No detection history yet</p>
              <p className="opacity-50 text-sm">
                Start detecting signs to build your history
              </p>
            </div>
          ) : (
            <div className="space-y-4 max-h-[400px] overflow-y-auto">
              {/* Recent */}
              {groupedHistory.recent.length > 0 && (
                <div>
                  <h4 className="text-xs font-medium opacity-70 mb-2">
                    Last Hour
                  </h4>
                  <div className="space-y-1">
                    {groupedHistory.recent.map((item) => (
                      <HistoryItem
                        key={item.id}
                        item={item}
                        formatTime={formatTime}
                        getConfidenceBadge={getConfidenceBadge}
                      />
                    ))}
                  </div>
                </div>
              )}

              {/* Today */}
              {groupedHistory.today.length > 0 && (
                <div>
                  <h4 className="text-xs font-medium opacity-70 mb-2">
                    Earlier Today
                  </h4>
                  <div className="space-y-1">
                    {groupedHistory.today.map((item) => (
                      <HistoryItem
                        key={item.id}
                        item={item}
                        formatTime={formatTime}
                        getConfidenceBadge={getConfidenceBadge}
                      />
                    ))}
                  </div>
                </div>
              )}

              {/* Earlier */}
              {groupedHistory.earlier.length > 0 && (
                <div>
                  <h4 className="text-xs font-medium opacity-70 mb-2">
                    Earlier
                  </h4>
                  <div className="space-y-1">
                    {groupedHistory.earlier.slice(0, 20).map((item) => (
                      <HistoryItem
                        key={item.id}
                        item={item}
                        formatTime={formatTime}
                        getConfidenceBadge={getConfidenceBadge}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Individual history item
 */
function HistoryItem({ item, formatTime, getConfidenceBadge }) {
  return (
    <div className="history-item flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-base-300 transition-all">
      <span className="text-xl font-bold min-w-[40px]">{item.gesture}</span>
      <div className="flex-1">
        <div className="flex items-center gap-2">
          <span
            className={`px-2 py-0.5 rounded text-xs ${getConfidenceBadge(item.confidence)}`}
          >
            {Math.round(item.confidence * 100)}%
          </span>
          <span className="text-xs opacity-60">{item.language}</span>
        </div>
      </div>
      <span className="text-xs opacity-60">{formatTime(item.timestamp)}</span>
    </div>
  );
}

export default HistoryPanel;
