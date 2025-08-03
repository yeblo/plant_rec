# app.py - Main Flask Application
from flask import Flask, render_template, request, jsonify, session
from datetime import datetime, timedelta
import json
import uuid
import math

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

# Plant care database - base system
PLANT_DATABASE = {
    'Succulent': {'water_days': 14, 'light_needs': 'bright', 'difficulty': 'easy'},
    'Snake Plant': {'water_days': 10, 'light_needs': 'low', 'difficulty': 'easy'},
    'Pothos': {'water_days': 7, 'light_needs': 'medium', 'difficulty': 'easy'},
    'Fiddle Leaf Fig': {'water_days': 7, 'light_needs': 'bright', 'difficulty': 'medium'},
    'Peace Lily': {'water_days': 5, 'light_needs': 'medium', 'difficulty': 'medium'},
    'Orchid': {'water_days': 10, 'light_needs': 'bright', 'difficulty': 'hard'},
    'Fern': {'water_days': 3, 'light_needs': 'low', 'difficulty': 'medium'},
    'Monstera': {'water_days': 8, 'light_needs': 'bright', 'difficulty': 'medium'}
}

class PlantCareSystem:
    def __init__(self):
        self.plants = {}
        self.system_log = []
    
    def add_system_log(self, action, reason):
        """Add entry to system adaptation log"""
        self.system_log.append({
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'action': action,
            'reason': reason
        })
        # Keep only last 15 entries
        self.system_log = self.system_log[-15:]
    
    def add_plant(self, name, plant_type):
        """Add a new plant to the system"""
        if plant_type not in PLANT_DATABASE:
            return None
        
        base_data = PLANT_DATABASE[plant_type]
        plant_id = str(uuid.uuid4())
        
        # Initialize plant with base schedule
        last_watered = datetime.now() - timedelta(days=base_data['water_days'])
        
        plant = {
            'id': plant_id,
            'name': name,
            'type': plant_type,
            'original_water_days': base_data['water_days'],
            'adapted_water_days': base_data['water_days'],
            'light_needs': base_data['light_needs'],
            'difficulty': base_data['difficulty'],
            'last_watered': last_watered.isoformat(),
            'health': 'good',
            'confidence': 100,
            'watering_history': [],
            'health_history': [],
            'adaptation_history': [],
            'recently_watered': False
        }
        
        self.plants[plant_id] = plant
        self.add_system_log(
            f"Added {name} ({plant_type})",
            f"Starting with {base_data['water_days']}-day watering schedule"
        )
        
        return plant_id
    
    def adapt_plant_care(self, plant, action, health=None):
        """Core adaptive logic - learns and adjusts based on user behavior"""
        current_time = datetime.now()
        log_message = ''
        reason_for_change = ''
        
        if action == 'watered':
            last_watered = datetime.fromisoformat(plant['last_watered'])
            days_since_last = (current_time - last_watered).days
            scheduled_days = plant['adapted_water_days']
            
            # Track watering pattern
            watering_record = {
                'date': current_time.isoformat(),
                'days_since': days_since_last,
                'scheduled': scheduled_days,
                'early': days_since_last < scheduled_days - 1,
                'late': days_since_last > scheduled_days + 1
            }
            
            plant['watering_history'].append(watering_record)
            plant['watering_history'] = plant['watering_history'][-10:]  # Keep last 10
            plant['last_watered'] = current_time.isoformat()
            plant['recently_watered'] = True
            
            # Analyze recent watering pattern
            recent = plant['watering_history'][-5:]
            if len(recent) >= 3:
                avg_days_between = sum(r['days_since'] for r in recent) / len(recent)
                early_waterings = sum(1 for r in recent if r['early'])
                late_waterings = sum(1 for r in recent if r['late'])
                
                # Adaptation rules based on watering behavior
                if early_waterings >= 3:
                    # User consistently waters early - reduce schedule
                    new_schedule = max(2, int(avg_days_between))
                    if new_schedule != plant['adapted_water_days']:
                        old_schedule = plant['adapted_water_days']
                        plant['adapted_water_days'] = new_schedule
                        reason_for_change = f"Reduced watering schedule from {old_schedule} to {new_schedule} days (you water early {early_waterings}/5 times)"
                        log_message = f"{plant['name']}: Schedule adapted to match your watering pattern"
                
                elif late_waterings >= 3:
                    # User consistently waters late - increase schedule
                    new_schedule = min(21, math.ceil(avg_days_between))
                    if new_schedule != plant['adapted_water_days']:
                        old_schedule = plant['adapted_water_days']
                        plant['adapted_water_days'] = new_schedule
                        reason_for_change = f"Increased watering schedule from {old_schedule} to {new_schedule} days (you water late {late_waterings}/5 times)"
                        log_message = f"{plant['name']}: Schedule extended to match your availability"
        
        elif action == 'health_update' and health:
            previous_health = 'good'
            if plant['health_history']:
                previous_health = plant['health_history'][-1]['health']
            
            # Track health history
            health_record = {
                'date': current_time.isoformat(),
                'health': health,
                'water_days': plant['adapted_water_days']
            }
            plant['health_history'].append(health_record)
            plant['health_history'] = plant['health_history'][-10:]  # Keep last 10
            plant['health'] = health
            
            # Adaptation based on health feedback
            if health == 'poor' and previous_health != 'poor':
                if plant.get('recently_watered', False):
                    # Plant is doing poorly soon after watering - might be overwatering
                    old_schedule = plant['adapted_water_days']
                    plant['adapted_water_days'] = min(21, plant['adapted_water_days'] + 2)
                    reason_for_change = f"Increased watering interval by 2 days due to poor health (possible overwatering)"
                    log_message = f"{plant['name']}: Reduced watering frequency due to health concerns"
                else:
                    # Plant doing poorly, not recently watered - might need more water
                    old_schedule = plant['adapted_water_days']
                    plant['adapted_water_days'] = max(2, plant['adapted_water_days'] - 1)
                    reason_for_change = f"Decreased watering interval by 1 day due to poor health (possible underwatering)"
                    log_message = f"{plant['name']}: Increased watering frequency due to health concerns"
            
            elif health == 'excellent' and plant['adapted_water_days'] != plant['original_water_days']:
                # Plant is thriving with adapted schedule
                log_message = f"{plant['name']}: Thriving with adapted care schedule"
                reason_for_change = f"Plant health is excellent with current {plant['adapted_water_days']}-day schedule"
            
            # Reset recently watered flag after health update
            plant['recently_watered'] = False
        
        # Update confidence based on adaptation history
        adaptations = len(plant['adaptation_history'])
        plant['confidence'] = max(50, 100 - (adaptations * 10))
        
        # Log adaptation if there was a change
        if reason_for_change:
            adaptation_record = {
                'date': current_time.isoformat(),
                'change': reason_for_change,
                'old_schedule': plant.get('old_schedule', plant['adapted_water_days']),
                'new_schedule': plant['adapted_water_days']
            }
            plant['adaptation_history'].append(adaptation_record)
            plant['adaptation_history'] = plant['adaptation_history'][-5:]  # Keep last 5
            
            self.add_system_log(log_message, reason_for_change)
        
        return plant
    
    def get_plant_status(self, plant):
        """Determine watering status of a plant"""
        last_watered = datetime.fromisoformat(plant['last_watered'])
        next_watering = last_watered + timedelta(days=plant['adapted_water_days'])
        days_until = (next_watering - datetime.now()).days
        
        if days_until < 0:
            return 'overdue', abs(days_until)
        elif days_until == 0:
            return 'due', 0
        elif days_until == 1:
            return 'soon', 1
        else:
            return 'healthy', days_until
    
    def water_plant(self, plant_id):
        """Water a plant and apply adaptive learning"""
        if plant_id not in self.plants:
            return None
        
        plant = self.plants[plant_id]
        self.plants[plant_id] = self.adapt_plant_care(plant, 'watered')
        return self.plants[plant_id]
    
    def update_plant_health(self, plant_id, health):
        """Update plant health and apply adaptive learning"""
        if plant_id not in self.plants or health not in ['poor', 'good', 'excellent']:
            return None
        
        plant = self.plants[plant_id]
        self.plants[plant_id] = self.adapt_plant_care(plant, 'health_update', health)
        return self.plants[plant_id]

# Initialize the plant care system
plant_system = PlantCareSystem()

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html', plant_types=list(PLANT_DATABASE.keys()))

@app.route('/api/plants', methods=['GET'])
def get_plants():
    """Get all plants with their status"""
    plants_with_status = []
    for plant in plant_system.plants.values():
        status, days = plant_system.get_plant_status(plant)
        plant_data = plant.copy()
        plant_data['status'] = status
        plant_data['days_until_watering'] = days
        plants_with_status.append(plant_data)
    
    return jsonify(plants_with_status)

@app.route('/api/plants', methods=['POST'])
def add_plant():
    """Add a new plant"""
    data = request.get_json()
    name = data.get('name', '').strip()
    plant_type = data.get('type', '')
    
    if not name or plant_type not in PLANT_DATABASE:
        return jsonify({'error': 'Invalid plant name or type'}), 400
    
    plant_id = plant_system.add_plant(name, plant_type)
    if plant_id:
        return jsonify({'success': True, 'plant_id': plant_id})
    else:
        return jsonify({'error': 'Failed to add plant'}), 500

@app.route('/api/plants/<plant_id>/water', methods=['POST'])
def water_plant(plant_id):
    """Water a specific plant"""
    plant = plant_system.water_plant(plant_id)
    if plant:
        return jsonify({'success': True, 'plant': plant})
    else:
        return jsonify({'error': 'Plant not found'}), 404

@app.route('/api/plants/<plant_id>/health', methods=['POST'])
def update_plant_health(plant_id):
    """Update plant health"""
    data = request.get_json()
    health = data.get('health')
    
    plant = plant_system.update_plant_health(plant_id, health)
    if plant:
        return jsonify({'success': True, 'plant': plant})
    else:
        return jsonify({'error': 'Plant not found or invalid health status'}), 404

@app.route('/api/system-log', methods=['GET'])
def get_system_log():
    """Get system adaptation log"""
    return jsonify(plant_system.system_log)

@app.route('/api/initialize-demo', methods=['POST'])
def initialize_demo():
    """Initialize with demo plants"""
    demo_plants = [
        {'name': 'Ruby', 'type': 'Snake Plant'},
        {'name': 'Sunny', 'type': 'Succulent'}
    ]
    
    plant_ids = []
    for plant_data in demo_plants:
        plant_id = plant_system.add_plant(plant_data['name'], plant_data['type'])
        if plant_id:
            plant_ids.append(plant_id)
    
    return jsonify({'success': True, 'plant_ids': plant_ids})

if __name__ == '__main__':
    app.run(debug=True)