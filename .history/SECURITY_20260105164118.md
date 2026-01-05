# 🔒 Security & Environment Setup

## ⚠️ CRITICAL: Never commit `.env` to Git

This project uses a `.env` file to store API keys and sensitive credentials. **The file is already gitignored**, but it's important to understand why:

### What's in `.env`?
- **GROQ_API_KEY** — Free AI API access (Groq Cloud)
- **MONGO_URI** — Database connection string (MongoDB Atlas)
- **AZURE_OPENAI_API_KEY** — (Optional fallback)
- **AZURE_COSMOS_KEY** — (Optional fallback)

### Why it's dangerous
If `.env` is ever committed to GitHub, anyone with access can:
- Use your API keys to run up charges (or degrade your service)
- Access your database and steal/modify data
- Impersonate your backend

### How we're protecting it

**1. `.gitignore` blocks it**
```
.env              # Your real keys (NEVER COMMIT)
.env.local        # Local overrides
.env.*.local      # Environment-specific overrides
```

**2. Use `.env.example` as a template**
```bash
cp .env.example .env
```
Then fill in your real keys into `.env` (file is ignored by git).

## 🔑 Setting Up Your Keys

### 1. **Groq API Key** (Free, no credit card)
- Go to [console.groq.com](https://console.groq.com)
- Click "API Keys"
- Create new key
- Copy the full key (`gsk_...`)
- Paste into `.env`:
  ```
  GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxx
  ```

### 2. **MongoDB URI** (Free M0 tier)
- Go to [mongodb.com/atlas](https://mongodb.com/atlas)
- Create cluster
- Click "Connect"
- Choose "Drivers" → Python
- Copy connection string
- Replace `<password>` with your actual password
- Paste into `.env`:
  ```
  MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/
  ```

### 3. **Azure OpenAI** (Optional — fallback only)
Only needed if Groq fails. Skip if using free tier only.

## ✅ Verification Checklist

Before pushing to GitHub:
```bash
# 1. Verify .env is ignored
git status | grep .env
# Should show NO .env file (empty output)

# 2. Verify .gitignore exists
git status | grep .gitignore
# Should show .gitignore is staged/committed

# 3. Check commit history has no .env
git log --name-only | grep "\.env"
# Should show NO matches

# 4. Test your keys work
python -m uvicorn app.main:app --reload
# Navigate to http://localhost:8000/docs
# Try POST /api/v1/courses/generate
```

## 🚨 If you accidentally expose a key

**DO THIS IMMEDIATELY:**

1. **Regenerate the key in the service console**
   - Groq: console.groq.com → delete old key
   - MongoDB: Atlas dashboard → change password
   - Azure: Azure Portal → regenerate key

2. **Update `.env` with new key**
   ```bash
   GROQ_API_KEY=gsk_your_new_key_here
   ```

3. **Commit the security fix**
   ```bash
   git add .gitignore
   git commit -m "Security: Add .gitignore to prevent key exposure"
   git push
   ```

4. **Check if key was in history** (experts only)
   ```bash
   # Search git history for the old key
   git log -p | grep "gsk_"
   # If found, you may need to use git-filter-branch to clean history
   # Contact Byron if needed
   ```

## 📝 Environment Template

Copy this into your `.env` and fill in YOUR values:

```bash
# CogniAdapt Environment Variables
# Never commit this file to Git

# Primary Stack (Free - Guerrilla Stack)
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxx
MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/

# Fallback (Optional)
AZURE_OPENAI_API_KEY=your_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_COSMOS_ENDPOINT=https://your-cosmos.documents.azure.com:443/
AZURE_COSMOS_KEY=your_key_here

# App Settings
DEBUG=true
APP_NAME=CogniAdapt
```

## 🔐 Best Practices

✅ **DO:**
- Keep `.env` in `.gitignore` (already done)
- Use `.env.example` to show template structure
- Use different keys for dev, staging, production
- Rotate keys regularly (quarterly minimum)
- Use managed identities in cloud environments (Azure/AWS)

❌ **DON'T:**
- Hardcode secrets in Python files
- Print secrets in logs or error messages
- Share `.env` file via email/Slack
- Use same key for multiple environments
- Commit `.env` to any branch (main, dev, feature branches)

## 🆘 Questions?

- Contact Byron before pushing sensitive changes
- Always verify `git status` before `git push`
- When in doubt, regenerate the key
