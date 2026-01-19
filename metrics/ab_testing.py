import random
from typing import Dict, Any

class ABTesting:
    def __init__(self):
        self.experiments = {}
        
    def create_experiment(self, name: str, variants: Dict[str, float]):
        self.experiments[name] = {
            'variants': variants,
            'results': {variant: {'impressions': 0, 'conversions': 0} 
                       for variant in variants.keys()}
        }
        
    def get_variant(self, experiment_name: str, user_id: str) -> str:
        if experiment_name not in self.experiments:
            raise ValueError(f"Unknown experiment: {experiment_name}")
            
        random.seed(user_id)
        roll = random.random()
        
        cumulative = 0
        for variant, weight in self.experiments[experiment_name]['variants'].items():
            cumulative += weight
            if roll <= cumulative:
                return variant
                
        return list(self.experiments[experiment_name]['variants'].keys())[0]
