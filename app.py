import openai
import speech_recognition as sr
import pyttsx3
import tkinter as tk
from tkinter import scrolledtext

# OpenAI API Key
api_key = ""

# Initialize text-to-speech engine
engine = pyttsx3.init()
engine.setProperty('rate', 150)  # Speed of speech

# Function to recognize speech
def recognize_speech():
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        status_label.config(text="Listening...")
        recognizer.adjust_for_ambient_noise(source)
        try:
            audio = recognizer.listen(source)
            status_label.config(text="Processing...")
            text = recognizer.recognize_google(audio)
            input_textbox.delete("1.0", tk.END)
            input_textbox.insert(tk.END, text)
            return text
        except sr.UnknownValueError:
            status_label.config(text="Could not understand audio.")
        except sr.RequestError:
            status_label.config(text="Speech recognition service error.")

client = openai.OpenAI(api_key=api_key)
# Function to get response from OpenAI
import openai
import langdetect  # For detecting language
import pyttsx3

# Initialize OpenAI client
client = openai.OpenAI(api_key=api_key)

# Initialize text-to-speech engine
engine = pyttsx3.init()

# Function to detect language
def detect_language(text):
    try:
        return langdetect.detect(text)
    except:
        return "unknown"

# Function to handle OpenAI responses
def get_openai_response(text):
    try:
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": text}]
        )
        ai_response = response.choices[0].message.content
        
        # Detect language
        language = detect_language(ai_response)
        
        # Tamil support in text-to-speech (may require additional configuration)
        if language == "ta":  # 'ta' is the language code for Tamil
            engine.setProperty('voice', 'tamil')  # Ensure a Tamil voice is available
        else:
            engine.setProperty('voice', 'english')  # Default to English
        
        # Speak out the response
        engine.say(ai_response)
        engine.runAndWait()
        
        return ai_response

    except Exception as e:
        return f"Error: {str(e)}"


# Function to handle conversation
def handle_conversation():
    user_text = recognize_speech()
    if user_text:
        response = get_openai_response(user_text)
        output_textbox.delete("1.0", tk.END)
        output_textbox.insert(tk.END, response)
        engine.say(response)
        engine.runAndWait()
        status_label.config(text="Ready")

# Create UI
root = tk.Tk()
root.title("Voice AI Assistant")
root.geometry("500x400")

status_label = tk.Label(root, text="Ready", font=("Arial", 12))
status_label.pack()

input_textbox = scrolledtext.ScrolledText(root, height=3, wrap=tk.WORD)
input_textbox.pack(padx=10, pady=10, fill=tk.BOTH)

output_textbox = scrolledtext.ScrolledText(root, height=5, wrap=tk.WORD)
output_textbox.pack(padx=10, pady=10, fill=tk.BOTH)

speak_button = tk.Button(root, text="Speak", command=handle_conversation, font=("Arial", 14))
speak_button.pack(pady=10)

root.mainloop()
