# 🚀 Free Deployment Guide for AML Money Flow Tracer

This guide shows you how to deploy your AML application for free using various platforms.

## 📋 Prerequisites

1. **GitHub Account**: For version control and deployment
2. **Environment Variables**: Set up your API keys
3. **Updated Requirements**: Ensure all dependencies are listed

## 🎯 Option 1: GitHub Pages + Vercel (Recommended)

**GitHub Pages** for frontend + **Vercel** for API - completely free, no credit card required!

### Steps:
1. **Deploy API to Vercel**:
   ```bash
   npm install -g vercel
   vercel --prod
   ```

2. **Deploy Frontend to GitHub Pages**:
   - Go to your GitHub repository
   - Go to **Settings** → **Pages**
   - Set **Source** to **GitHub Actions**
   - Push your code - it will auto-deploy!

3. **Update API URL**:
   - Edit `Frontend/script.js`
   - Replace `your-vercel-app.vercel.app` with your actual Vercel URL

4. **Your app will be live at**:
   - Frontend: `https://your-username.github.io/your-repo-name`
   - API: `https://your-app.vercel.app`

## 🎯 Option 2: Railway

**Railway** provides excellent performance and easy deployment.

### Steps:
1. **Install Railway CLI**:
   ```bash
   npm install -g @railway/cli
   ```

2. **Deploy**:
   ```bash
   railway login
   railway init
   railway up
   ```

3. **Set Environment Variables**:
   ```bash
   railway variables set ETHERSCAN_API_KEY=your_key_here
   railway variables set BSCSCAN_API_KEY=your_key_here
   ```

4. **Get URL**:
   ```bash
   railway domain
   ```

## 🎯 Option 3: Vercel (Frontend + API)

**Vercel** is perfect for full-stack applications.

### Steps:
1. **Install Vercel CLI**:
   ```bash
   npm install -g vercel
   ```

2. **Deploy**:
   ```bash
   vercel
   ```

3. **Follow the prompts**:
   - Link to existing project: `No`
   - Project name: `aml-money-flow-tracer`
   - Directory: `.`
   - Override settings: `No`

4. **Set Environment Variables**:
   ```bash
   vercel env add ETHERSCAN_API_KEY
   vercel env add BSCSCAN_API_KEY
   ```

## 🎯 Option 4: Heroku (Alternative)

**Heroku** has a free tier with some limitations.

### Steps:
1. **Install Heroku CLI**:
   ```bash
   # macOS
   brew install heroku/brew/heroku
   
   # Windows
   # Download from https://devcenter.heroku.com/articles/heroku-cli
   ```

2. **Create Procfile**:
   ```bash
   echo "web: uvicorn main:app --host 0.0.0.0 --port \$PORT" > Procfile
   ```

3. **Deploy**:
   ```bash
   heroku login
   heroku create aml-money-flow-tracer
   git push heroku main
   ```

4. **Set Environment Variables**:
   ```bash
   heroku config:set ETHERSCAN_API_KEY=your_key_here
   heroku config:set BSCSCAN_API_KEY=your_key_here
   ```

## 🎯 Option 5: Netlify (Frontend Only)

For frontend-only deployment with API calls to a separate backend.

### Steps:
1. **Create netlify.toml**:
   ```toml
   [build]
     publish = "Frontend"
     command = "echo 'No build required'"
   
   [[redirects]]
     from = "/api/*"
     to = "https://your-backend-url.com/api/:splat"
     status = 200
   ```

2. **Deploy**:
   - Go to [netlify.com](https://netlify.com)
   - Drag and drop the `Frontend` folder
   - Or connect your GitHub repository

## 🔧 Environment Variables

Set these in your deployment platform:

```bash
# Required for Ethereum/Tether functionality
ETHERSCAN_API_KEY=your_etherscan_api_key_here

# Required for BNB functionality  
BSCSCAN_API_KEY=your_bscscan_api_key_here

# Optional: Database URL (if using external database)
DATABASE_URL=your_database_url_here
```

## 📝 API Keys Setup

### Etherscan API Key:
1. Go to [etherscan.io](https://etherscan.io)
2. Create account and verify email
3. Go to "My Account" → "API Keys"
4. Create new API key
5. Copy the key to your environment variables

### BSCScan API Key:
1. Go to [bscscan.com](https://bscscan.com)
2. Create account and verify email
3. Go to "My Account" → "API Keys"
4. Create new API key
5. Copy the key to your environment variables

## 🧪 Testing Your Deployment

### 1. Health Check
```bash
curl https://your-app-url.com/health
```

### 2. Test API Endpoint
```bash
curl -X POST "https://your-app-url.com/trace-money-flow?address=1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa&blockchain=bitcoin&max_depth=2&min_amount=0.001"
```

### 3. Test Frontend
- Open your deployed URL in a browser
- Try tracing a Bitcoin address
- Check if results are displayed correctly

## 🔍 Troubleshooting

### Common Issues:

1. **Build Failures**:
   - Check if all dependencies are in `requirements.txt`
   - Verify Python version compatibility
   - Check build logs for specific errors

2. **API Connection Errors**:
   - Verify environment variables are set correctly
   - Check if API keys are valid
   - Ensure CORS is configured properly

3. **Frontend Not Loading**:
   - Check if static files are being served correctly
   - Verify API URL is correct in production
   - Check browser console for errors

4. **Rate Limiting**:
   - Some APIs have rate limits on free tiers
   - Consider upgrading API keys for production use

## 📊 Monitoring

### Free Monitoring Options:
- **Uptime Robot**: Monitor your app's availability
- **Google Analytics**: Track frontend usage
- **Logs**: Check deployment platform logs for errors

## 💰 Cost Optimization

### Free Tier Limits:
- **Render**: 750 hours/month free
- **Railway**: $5 credit/month
- **Vercel**: 100GB bandwidth/month
- **Heroku**: 550-1000 dyno hours/month
- **Netlify**: 100GB bandwidth/month

### Tips:
- Use environment variables for API keys
- Implement proper error handling
- Cache responses when possible
- Monitor usage to stay within limits

## 🚀 Quick Deploy Commands

### Render (One Command):
```bash
# After pushing to GitHub
# Just connect your repo on render.com
```

### Railway:
```bash
railway login && railway up
```

### Vercel:
```bash
vercel --prod
```

### Heroku:
```bash
heroku create && git push heroku main
```

## 🎉 Success!

Once deployed, your AML Money Flow Tracer will be available at your chosen platform's URL. Share it with others and start tracing money flows!

---

**Need Help?** Check the platform-specific documentation or create an issue in your repository. 