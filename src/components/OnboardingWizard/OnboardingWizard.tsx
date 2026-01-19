import React, { useState } from 'react';
import WizardStep from './WizardStep';
import ProgressIndicator from './ProgressIndicator';
import '../styles/OnboardingWizard.css';

const STEPS = [
  { id: 'workspace', label: 'Workspace Setup' },
  { id: 'branches', label: 'Branches Creation' },
  { id: 'pos', label: 'POS Upload' },
  { id: 'mapping', label: 'Data Mapping' },
  { id: 'deposits', label: 'Deposits Setup' },
  { id: 'ar-ap', label: 'AR/AP Configuration' },
  { id: 'events', label: 'Events Setup' },
  { id: 'assumptions', label: 'Assumptions' }
];

export const OnboardingWizard: React.FC = () => {
  const [currentStep, setCurrentStep] = useState(0);
  const [completedSteps, setCompletedSteps] = useState<Set<number>>(new Set());
  const [readinessScore, setReadinessScore] = useState(0);

  const handleNext = async () => {
    if (await validateCurrentStep()) {
      setCompletedSteps(prev => new Set(prev).add(currentStep));
      setCurrentStep(prev => Math.min(prev + 1, STEPS.length - 1));
      updateReadinessScore();
    }
  };

  const handleBack = () => {
    setCurrentStep(prev => Math.max(prev - 1, 0));
  };

  const validateCurrentStep = async () => {
    // Step-specific validation logic here
    return true;
  };

  const updateReadinessScore = () => {
    const score = (completedSteps.size / STEPS.length) * 100;
    setReadinessScore(Math.round(score));
  };

  return (
    <div className="onboarding-wizard">
      <ProgressIndicator 
        steps={STEPS}
        currentStep={currentStep}
        completedSteps={completedSteps}
      />
      
      <div className="readiness-score">
        Data Readiness: {readinessScore}%
      </div>

      <WizardStep
        step={STEPS[currentStep]}
        onNext={handleNext}
        onBack={handleBack}
        isFirstStep={currentStep === 0}
        isLastStep={currentStep === STEPS.length - 1}
      />
    </div>
  );
};

export default OnboardingWizard;
