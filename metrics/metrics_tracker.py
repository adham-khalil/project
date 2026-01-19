import yaml
from datetime import datetime
import pandas as pd

class MetricsTracker:
    def __init__(self, config_path='metrics_config.yaml'):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
    def track_metric(self, metric_name, value, timestamp=None):
        if timestamp is None:
            timestamp = datetime.now()
        
        if metric_name not in self.config['success_metrics']:
            raise ValueError(f"Unknown metric: {metric_name}")
            
        return {
            'metric': metric_name,
            'value': value,
            'timestamp': timestamp,
            'target': self.config['success_metrics'][metric_name]['target']
        }
        
    def generate_dashboard(self, metrics_data):
        df = pd.DataFrame(metrics_data)
        return df.pivot_table(
            index='timestamp',
            columns='metric',
            values='value'
        )
