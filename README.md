# Stock Price Dashboard

A simple web app built with Python and Streamlit that lets users check live stock prices by entering a ticker symbol.

## Features
- Live price lookup using the Finnhub API  
- Daily price chart  
- Company info including market cap and exchange  
- Moving averages (10-day and 50-day)

## Tech Stack
- Python  
- Streamlit  
- Finnhub API  
- Pandas  

## How to Run Locally
1. Clone the repo  
2. Install dependencies  
   pip install -r requirements.txt  
3. Add your Finnhub API key to  
   .streamlit/secrets.toml  
4. Run the app  
   streamlit run app.py  

## Note
API keys are stored locally and are not included in this repository.
