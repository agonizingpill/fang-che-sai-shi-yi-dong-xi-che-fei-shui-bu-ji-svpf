from domain.wash_bays_api import router as wash_bays
from domain.water_checks_api import router as water_checks
from domain.overflow_cards_api import router as overflow_cards
from domain.water_handoffs_api import router as water_handoffs
from domain.turbidity_calibrations_api import router as turbidity_calibrations
from domain.turbidity_borrows_api import router as turbidity_borrows
from domain.turbidity_readings_api import router as turbidity_readings

routers = (wash_bays, water_checks, overflow_cards, water_handoffs,
           turbidity_calibrations, turbidity_borrows, turbidity_readings)
