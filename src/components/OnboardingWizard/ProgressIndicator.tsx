import React from 'react';

interface ProgressIndicatorProps {
  steps: Array<{ id: string; label: string }>;
  currentStep: number;
  completedSteps: Set<number>;
}

const ProgressIndicator: React.FC<ProgressIndicatorProps> = ({
  steps,
  currentStep,
  completedSteps,
}) => {
  return (
    <div className="progress-indicator">
      {steps.map((step, index) => (
        <div
          key={step.id}
          className={`progress-step ${
            index === currentStep ? 'active' : ''
          } ${completedSteps.has(index) ? 'completed' : ''}`}
        >
          <div className="step-number">{index + 1}</div>
          <div className="step-label">{step.label}</div>
        </div>
      ))}
    </div>
  );
};

export default ProgressIndicator;
