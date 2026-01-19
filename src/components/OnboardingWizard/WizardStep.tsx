import React from 'react';

interface WizardStepProps {
  step: {
    id: string;
    label: string;
  };
  onNext: () => void;
  onBack: () => void;
  isFirstStep: boolean;
  isLastStep: boolean;
}

const WizardStep: React.FC<WizardStepProps> = ({
  step,
  onNext,
  onBack,
  isFirstStep,
  isLastStep,
}) => {
  return (
    <div className="wizard-step">
      <h2>{step.label}</h2>
      
      <div className="step-content">
        {/* Step-specific content will be rendered here */}
      </div>

      <div className="step-actions">
        {!isFirstStep && (
          <button onClick={onBack} className="back-button">
            Back
          </button>
        )}
        <button 
          onClick={onNext}
          className="next-button"
        >
          {isLastStep ? 'Complete' : 'Next'}
        </button>
      </div>
    </div>
  );
};

export default WizardStep;
