import type { Meta, StoryObj } from '@storybook/react';
import { TrustStrip, KPITile, InsightCard, AlertCard, ExplainDrawer } from './fe-005-component-implementations';

// TrustStrip Stories
export const trustStripMeta: Meta<typeof TrustStrip> = {
  title: 'Components/TrustStrip',
  component: TrustStrip,
  tags: ['autodocs'],
};

export const DefaultTrustStrip: StoryObj<typeof TrustStrip> = {
  args: {
    sources: [
      { name: 'Analytics', status: 'active', confidence: 98 },
      { name: 'ML Model', status: 'active', confidence: 85 },
      { name: 'External API', status: 'error', confidence: 0 },
    ],
    lastUpdated: new Date(),
  },
};

// KPITile Stories
export const kpiTileMeta: Meta<typeof KPITile> = {
  title: 'Components/KPITile',
  component: KPITile,
  tags: ['autodocs'],
};

export const PositiveTrend: StoryObj<typeof KPITile> = {
  args: {
    value: 1234,
    label: 'Total Revenue',
    trend: {
      direction: 'up',
      percentage: 12.5,
    },
    comparisonPeriod: 'last month',
  },
};

export const NegativeTrend: StoryObj<typeof KPITile> = {
  args: {
    value: 567,
    label: 'Active Users',
    trend: {
      direction: 'down',
      percentage: 5.2,
    },
    comparisonPeriod: 'yesterday',
  },
};

// InsightCard Stories
export const insightCardMeta: Meta<typeof InsightCard> = {
  title: 'Components/InsightCard',
  component: InsightCard,
  tags: ['autodocs'],
};

export const DefaultInsightCard: StoryObj<typeof InsightCard> = {
  args: {
    insight: 'Revenue has increased by 25% in Q4 due to new product launches',
    citations: [
      { source: 'Quarterly Report', link: '#' },
      { source: 'Product Analytics', link: '#' },
    ],
    confidence: 95,
    actions: [
      { label: 'View Details', onClick: () => console.log('View details clicked') },
      { label: 'Share', onClick: () => console.log('Share clicked') },
    ],
  },
};

// AlertCard Stories
export const alertCardMeta: Meta<typeof AlertCard> = {
  title: 'Components/AlertCard',
  component: AlertCard,
  tags: ['autodocs'],
};

export const CriticalAlert: StoryObj<typeof AlertCard> = {
  args: {
    severity: 'critical',
    message: 'System performance degradation detected',
    timestamp: new Date(),
    actions: [
      { label: 'Investigate', onClick: () => console.log('Investigate clicked') },
      { label: 'Dismiss', onClick: () => console.log('Dismiss clicked') },
    ],
  },
};

export const LowAlert: StoryObj<typeof AlertCard> = {
  args: {
    severity: 'low',
    message: 'New feature announcement',
    timestamp: new Date(),
    actions: [
      { label: 'Learn More', onClick: () => console.log('Learn more clicked') },
      { label: 'Dismiss', onClick: () => console.log('Dismiss clicked') },
    ],
  },
};

// ExplainDrawer Stories
export const explainDrawerMeta: Meta<typeof ExplainDrawer> = {
  title: 'Components/ExplainDrawer',
  component: ExplainDrawer,
  tags: ['autodocs'],
};

export const DefaultExplainDrawer: StoryObj<typeof ExplainDrawer> = {
  args: {
    title: 'Revenue Analysis',
    sections: [
      {
        title: 'Overview',
        content: 'Detailed breakdown of revenue sources and growth factors.',
        sources: [
          { name: 'Financial Report', link: '#' },
          { name: 'Market Analysis', link: '#' },
        ],
      },
      {
        title: 'Key Drivers',
        content: 'Main factors contributing to revenue growth include...',
        sources: [
          { name: 'Sales Data', link: '#' },
        ],
      },
    ],
    onClose: () => console.log('Drawer closed'),
  },
};
