import streamlit as st
import requests
from google import genai
from google.genai import types
from google.genai.errors import APIError
import json
import os

# ⬅️ NEW IMPORT FOR HISTORY
from history_manager import load_history, save_message

# --- Configuration ---
if "GEMINI_API_KEY" not in st.secrets:
    st.error("Missing GEMINI_API_KEY. Please set it in your Streamlit secrets.")
    st.stop()

if "OPENWEATHER_API_KEY" not in st.secrets:
    st.error("Missing OPENWEATHER_API_KEY. Please set it in your Streamlit secrets.")
    st.stop()

# ---------------- Page Config and Styling ----------------
st.set_page_config(page_title="Personalized Travel Chatbot 🌍", page_icon="🌴", layout="centered")

st.markdown("""
    <style>
        body { background-color: #F8F9FB; color: #2C3E50; }
        .chat-box {
            background-color: #FFFFFF;
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 4px 10px rgba(0,0,0,0.1);
            max-height: 500px;
            overflow-y: auto;
            margin-bottom: 15px;
        }
        .chat-bubble {
            padding: 10px 15px;
            border-radius: 20px;
            margin: 8px 0;
            width: fit-content;
            max-width: 85%;
            line-height: 1.5;
        }
        .user { background-color: #E6F3F9; color: #0A3D62; margin-left: auto; }
        .bot { background-color: #DCF8C6; color: #1E8449; margin-right: auto; }
        .title { text-align: center; font-size: 32px; font-weight: 700; color: #34495E; }
        .subtitle { text-align: center; font-size: 18px; color: #95A5A6; }
    </style>
""", unsafe_allow_html=True)

st.markdown("<div class='title'>🧳 Personalized Travel Planner 🌴</div>", unsafe_allow_html=True)
st.markdown("<div class='subtitle'>Ask me anything about travel, including real-time weather! 🌦️</div>", unsafe_allow_html=True)
st.divider()

# --- Initialize Gemini Client ---
@st.cache_resource
def initialize_gemini_client():
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

client = initialize_gemini_client()

# ----------- LOAD PAST HISTORY (UI + LLM) --------------
stored_history = load_history()

# UI chat history setup
if "ui_chat_history" not in st.session_state:
    if stored_history:
        st.session_state.ui_chat_history = [(h["sender"], h["message"]) for h in stored_history]
    else:
        st.session_state.ui_chat_history = [
            ("Bot", "👋 Hello! I’m your AI Travel Planner. Tell me where you want to go!")
        ]

# LLM history setup
if "llm_history" not in st.session_state:
    initial_message = "👋 Hello! I’m your AI Travel Planner."
    st.session_state.llm_history = [
        types.Content(role="model", parts=[types.Part(text=initial_message)])
    ]

# --- Function Calling Tool ---
def get_weather(city: str) -> str:
    API_KEY = st.secrets["OPENWEATHER_API_KEY"]
    base_url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": API_KEY, "units": "metric"}

    try:
        response = requests.get(base_url, params=params)
        response.raise_for_status()
        data = response.json()

        return json.dumps({
            "city": city,
            "temperature_celsius": data["main"]["temp"],
            "description": data["weather"][0]["description"],
            "humidity_percent": data["main"]["humidity"],
            "wind_speed_m_per_s": data["wind"]["speed"]
        })

    except Exception as e:
        return json.dumps({"error": f"Weather API failed: {e}"})

# --- LLM Conversation Logic ---
def run_conversation(user_prompt):

    st.session_state.llm_history.append(
        types.Content(role="user", parts=[types.Part(text=user_prompt)])
    )

    config = types.GenerateContentConfig(
        tools=[get_weather],
        system_instruction="You are a helpful travel agent..."
    )

    response = client.models.generate_content(
        model='gemini-2.5-flash-preview-09-2025',
        contents=st.session_state.llm_history,
        config=config,
    )

    # Handle function call
    if response.function_calls:
        tool_outputs = []

        for fc in response.function_calls:
            if fc.name == "get_weather":
                city = fc.args.get("city", "")
                tool_output = get_weather(city)

                tool_outputs.append(
                    types.Part.from_function_response(
                        name="get_weather", response={"result": tool_output}
                    )
                )

        st.session_state.llm_history.append(response.candidates[0].content)
        st.session_state.llm_history.append(types.Content(role="tool", parts=tool_outputs))

        final = client.models.generate_content(
            model='gemini-2.5-flash-preview-09-2025',
            contents=st.session_state.llm_history,
            config=config,
        )

        st.session_state.llm_history.append(final.candidates[0].content)
        return final.text

    # Normal response
    st.session_state.llm_history.append(response.candidates[0].content)
    return response.text

# --- Chat UI Display ---
st.markdown("<div class='chat-box'>", unsafe_allow_html=True)

for sender, msg in st.session_state.ui_chat_history:
    bubble_class = "user" if sender == "You" else "bot"
    st.markdown(f"<div class='chat-bubble {bubble_class}'>{msg}</div>", unsafe_allow_html=True)

st.markdown("</div>", unsafe_allow_html=True)

# --- Input Section ---
user_input = st.chat_input("Ask me anything...")

if user_input:

    st.session_state.ui_chat_history.append(("You", user_input))
    save_message("You", user_input)

    try:
        with st.spinner("Thinking..."):
            bot_response = run_conversation(user_input)

        st.session_state.ui_chat_history.append(("Bot", bot_response))
        save_message("Bot", bot_response)

    except Exception as e:
        error_text = f"Error: {e}"
        st.session_state.ui_chat_history.append(("Bot", error_text))
        save_message("Bot", error_text)

    st.rerun()
