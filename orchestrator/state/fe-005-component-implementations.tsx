// Types
interface TrustStripProps {
  sources: Array<{
    name: string;
    status: 'active' | 'inactive' | 'error';
    confidence: number;
  }>;
  lastUpdated: Date;
}

interface KPITileProps {
  value: number;
  label: string;
  trend: {
    direction: 'up' | 'down' | 'neutral';
    percentage: number;
  };
  comparisonPeriod: string;
}

interface InsightCardProps {
  insight: string;
  citations: Array<{
    source: string;
    link: string;
  }>;
  confidence: number;
  actions: Array<{
    label: string;
    onClick: () => void;
  }>;
}

interface AlertCardProps {
  severity: 'low' | 'medium' | 'high' | 'critical';
  message: string;
  timestamp: Date;
  actions: Array<{
    label: string;
    onClick: () => void;
  }>;
}

interface ExplainDrawerProps {
  title: string;
  sections: Array<{
    title: string;
    content: string;
    sources?: Array<{
      name: string;
      link: string;
    }>;
  }>;
  onClose: () => void;
}

// Component Implementations
export const TrustStrip: React.FC<TrustStripProps> = ({
  sources,
  lastUpdated,
}) => {
  return (
    <div className="flex items-center justify-between p-4 bg-background border-b">
      <div className="flex gap-4">
        {sources.map((source) => (
          <div key={source.name} className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full bg-${source.status}`} />
            <span>{source.name}</span>
            <span>{source.confidence}%</span>
          </div>
        ))}
      </div>
      <time>{lastUpdated.toLocaleString()}</time>
    </div>
  );
};

export const KPITile: React.FC<KPITileProps> = ({
  value,
  label,
  trend,
  comparisonPeriod,
}) => {
  return (
    <div className="p-6 rounded-lg bg-card">
      <h3 className="text-lg font-medium">{label}</h3>
      <div className="text-3xl font-bold mt-2">{value}</div>
      <div className="flex items-center mt-2">
        <span className={`text-${trend.direction === 'up' ? 'success' : 'destructive'}`}>
          {trend.percentage}%
        </span>
        <span className="text-muted-foreground ml-2">vs {comparisonPeriod}</span>
      </div>
    </div>
  );
};

export const InsightCard: React.FC<InsightCardProps> = ({
  insight,
  citations,
  confidence,
  actions,
}) => {
  return (
    <div className="p-6 rounded-lg bg-card">
      <p className="text-lg">{insight}</p>
      <div className="mt-4">
        {citations.map((citation) => (
          <a key={citation.link} href={citation.link} className="text-primary text-sm block">
            {citation.source}
          </a>
        ))}
      </div>
      <div className="mt-4 flex items-center justify-between">
        <span className="text-sm text-muted-foreground">
          Confidence: {confidence}%
        </span>
        <div className="flex gap-2">
          {actions.map((action) => (
            <button
              key={action.label}
              onClick={action.onClick}
              className="px-4 py-2 rounded bg-primary text-primary-foreground"
            >
              {action.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export const AlertCard: React.FC<AlertCardProps> = ({
  severity,
  message,
  timestamp,
  actions,
}) => {
  return (
    <div className={`p-6 rounded-lg bg-${severity} text-${severity}-foreground`}>
      <div className="flex items-center justify-between">
        <span className="capitalize font-medium">{severity}</span>
        <time className="text-sm">{timestamp.toLocaleString()}</time>
      </div>
      <p className="mt-2">{message}</p>
      <div className="mt-4 flex gap-2">
        {actions.map((action) => (
          <button
            key={action.label}
            onClick={action.onClick}
            className="px-4 py-2 rounded bg-background text-foreground"
          >
            {action.label}
          </button>
        ))}
      </div>
    </div>
  );
};

export const ExplainDrawer: React.FC<ExplainDrawerProps> = ({
  title,
  sections,
  onClose,
}) => {
  return (
    <div className="fixed inset-y-0 right-0 w-96 bg-background border-l p-6">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-medium">{title}</h2>
        <button onClick={onClose} className="p-2">
          ✕
        </button>
      </div>
      <div className="space-y-6 overflow-y-auto max-h-[calc(100vh-100px)]">
        {sections.map((section) => (
          <div key={section.title}>
            <h3 className="font-medium mb-2">{section.title}</h3>
            <p>{section.content}</p>
            {section.sources && (
              <div className="mt-2">
                {section.sources.map((source) => (
                  <a
                    key={source.link}
                    href={source.link}
                    className="text-primary text-sm block"
                  >
                    {source.name}
                  </a>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
