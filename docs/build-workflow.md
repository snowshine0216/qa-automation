# Start of day / after git pull
npm install  # Only if package.json changed
npm run watch  # Leave this running

# In another terminal
source .venv/bin/activate
python manage.py runserver

# Make changes to JS/CSS
# Watch terminal shows auto-rebuild
# Refresh browser to see changes



# Check it completed successfully
npm list --depth=0

# Then build for development
npm run build:dev

# Verify the build
ls -la static/dist/
cat static/dist/manifest.json



# Rebuild when you make changes
npm run build:dev

# Run Django
python manage.py runserver