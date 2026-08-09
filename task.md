# Task List - AgroSaathi Enterprise Integration

- [/] **Phase 0: Location Fix**
    - [/] Restore `FarmLocation` model in `agro/models.py`
    - [/] Add `pin_hash` field to `Wallet` and update other fields/models (`InsuranceClaim`, `ClaimImage`, `Consultation` review fields)
    - [/] Create and run migrations
    - [ ] Write location resolver utility `get_user_location_context(request)` in a helper module
- [x] Implement new database models in `agro/models.py`
- [x] Create ModelForms in `agro/forms.py`
- [x] Implement CRUD views & business logic in `agro/views.py`
- [x] Design and refine Glassmorphism Bootstrap 5 templates
- [x] Run makemigrations and migrate
- [x] Final verification of all pages and functionalities
- [x] Fix tabs on Crop Disease Dashboard
- [x] Fix tabs and implement CRUD on Weather Dashboard
