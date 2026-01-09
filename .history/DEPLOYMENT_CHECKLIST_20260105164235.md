# 🚀 Deployment & Handoff Checklist

**Status**: V0 MVP Complete ✅  
**Target**: Production ready for Byron  
**Last Updated**: 2025  

---

## ✅ Pre-Deployment Tasks (Byron To-Do)

### 1. **Clone & Setup** (5 min)
- [ ] Clone repo: `git clone https://github.com/your-org/cogniadapt-backend.git`
- [ ] Enter directory: `cd cogniadapt-backend`
- [ ] Create `.env`: `cp .env.example .env`
- [ ] Install dependencies: `pip install -r requirements.txt`
- [ ] Read `SECURITY.md` for key setup

### 2. **Configure API Keys** (10 min)
- [ ] **Groq API** (free, no card)
  - Go to [console.groq.com](https://console.groq.com)
  - Create API key
  - Paste into `.env`: `GROQ_API_KEY=gsk_...`
- [ ] **MongoDB** (free M0 tier)
  - Go to [mongodb.com/atlas](https://mongodb.com/atlas)
  - Create cluster (free tier)
  - Copy connection string
  - Paste into `.env`: `MONGO_URI=mongodb+srv://...`
- [ ] **Azure (Optional)** — skip for dev, add later if needed

### 3. **Local Testing** (15 min)
```bash
# Start server
python -m uvicorn app.main:app --reload

# In browser: http://localhost:8000/docs

# Test these endpoints:
1. POST /api/v1/courses/generate
   Body: { "topic": "Machine Learning" }
   Expected: Course created with 5+ nodes

2. GET /api/v1/courses/{course_id}
   Expected: Full course with graph data

3. GET /api/v1/courses/{course_id}/progress
   Expected: Progress tracking with unlocked nodes

4. GET /api/v1/courses/{course_id}/nodes/{node_id}/content
   Expected: AI-generated lesson content

5. POST /api/v1/courses/{course_id}/nodes/{node_id}/quiz/attempt
   Body: { "answer": "your answer" }
   Expected: Score + mastery feedback
```

### 4. **Frontend Setup** (Byron's Next Sprint)
- [ ] Create React/Vite frontend (separate repo)
- [ ] Install dependencies: `npm create vite@latest frontend -- --template react`
- [ ] Create these components:
  - `CourseList.jsx` — Lists user's courses
  - `CourseGraph.jsx` — D3.js visualization of DAG
  - `Quiz.jsx` — Quiz form + grading UI
  - `Progress.jsx` — Completion % + node states
  - `Lesson.jsx` — Content display
- [ ] Connect to backend:
  ```javascript
  const API_BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";
  ```
- [ ] Test all 5 endpoints in browser
- [ ] Deploy to Vercel: `vercel`

### 5. **Production Deployment** (When ready)

#### Option A: Deploy Backend to Render (Free)
```bash
# 1. Push to GitHub
git add .
git commit -m "v0 MVP: Guerrilla Stack (Groq + MongoDB)"
git push

# 2. Create account at https://render.com (free tier)
# 3. Create new Web Service
# 4. Connect GitHub repo
# 5. Set environment variables:
#    GROQ_API_KEY=gsk_...
#    MONGO_URI=mongodb+srv://...
# 6. Set start command: ./start.sh
# 7. Deploy
```

#### Option B: Deploy Frontend to Vercel (Free)
```bash
# 1. Push frontend repo to GitHub
# 2. Go to https://vercel.com
# 3. Import project
# 4. Set environment: REACT_APP_API_URL=https://your-render-app.onrender.com
# 5. Deploy
```

---

## 📋 Code Quality Checks

Before each commit:
```bash
# 1. No hardcoded secrets
grep -r "gsk_" app/ --include="*.py"
grep -r "mongodb+srv" app/ --include="*.py"
# Should return NOTHING

# 2. No .env in git
git status | grep ".env"
# Should return NOTHING

# 3. All files formatted (optional but recommended)
black app/
isort app/

# 4. Type hints (optional)
mypy app/
```

---

## 🧪 Test Coverage (V0 Minimal)

**What Works:**
- ✅ Generate DAG (Groq → GraphData model → MongoDB)
- ✅ Serve nodes (tier-based unlocking)
- ✅ Deliver content (AI-generated + cached)
- ✅ Grade quiz (Groq evaluation → mastery logic)
- ✅ Mark mastered (unlocks children)
- ✅ Track progress (completion %, node states)
- ✅ Fallback mode (Cosmos DB if MongoDB unavailable)
- ✅ Mock mode (if all keys missing)

**What's Deferred (V1+):**
- User authentication (JWT/sessions)
- Application/Mastery path branching
- TTS/audio output
- PDF upload/parsing
- Quiz retry limits
- Accessibility enforcement

---

## 📞 Common Issues & Fixes

### Issue: "GROQ_API_KEY not found"
**Fix**: 
```bash
cat .env | grep GROQ_API_KEY
# If empty, go to console.groq.com, create key, paste into .env
```

### Issue: "Cannot connect to MongoDB"
**Fix**:
```bash
# 1. Verify MONGO_URI syntax in .env (should be mongodb+srv://...)
# 2. Check MongoDB Atlas cluster is running
# 3. Check IP whitelist: Atlas → Security → IP Whitelist → Add 0.0.0.0/0 (dev only!)
# 4. Test connection: python -c "import motor.motor_asyncio; print('OK')"
```

### Issue: "Course not found after generation"
**Fix**:
```bash
# This was a bug in v0.0.1, already fixed
# Ensure you're using latest code from main branch
git pull origin main
```

### Issue: "Quiz grading always returns 0 score"
**Fix**:
```bash
# Check Groq is responding: 
# 1. Verify GROQ_API_KEY in .env is correct
# 2. Check rate limits (free tier: 30 calls/min)
# 3. Look at server logs for "Provider: mock" (means Groq failed)
```

---

## 🔒 Security Reminders

- ✅ `.env` is in `.gitignore` (never commit it)
- ✅ `.env.example` is public template only (no real keys)
- ✅ `SECURITY.md` has setup instructions
- ⚠️ Regenerate keys if ever exposed in chat/email

**Before pushing to GitHub:**
```bash
git diff --cached app/ | grep -E "gsk_|mongodb+srv|GROQ_API"
# Should return NOTHING
```

---

## 📊 Architecture Summary

```
FastAPI (Python)
├── Groq (Free AI) → generate DAG
├── MongoDB (Free DB) → store courses/progress
└── Azure Cosmos (Fallback) → if MongoDB unavailable

Frontend: React/Vite (Vercel)
Backend: Render (free tier)
```

**No credit cards required to start.**

---

## 🎯 Next Steps for Byron

1. **Day 1**: Setup `.env`, run local tests
2. **Day 2-3**: Build React frontend (4 components)
3. **Day 3-4**: Connect frontend ↔ backend API
4. **Day 5**: Test with real users, gather feedback
5. **Day 6-7**: Deploy to Render + Vercel
6. **Week 2**: Add user auth (JWT), quiz retry logic

---

## 📞 Contact

- Questions? Check `SECURITY.md` and `README.md`
- Bugs? Create issue in GitHub
- New features? Add to `TODO.md`

**Good luck! 🚀**
