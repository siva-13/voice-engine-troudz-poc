import os
import json
import base64
import asyncio
import websockets
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.websockets import WebSocketDisconnect
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Connect, Say, Stream
from dotenv import load_dotenv

load_dotenv()

sample = [
  {
    "type": "function",
    "name": "add_user",
    "description": "Add a new user to the system and store in users.json. Use this to register a new user when the username is provided by the user.",
    "parameters": {
      "type": "object",
      "properties": {
        "username": {
          "type": "string",
          "description": "The username to add to the system."
        }
      },
      "required": ["username"]
    }
  },
  {
    "type": "function",
    "name": "user_exists",
    "description": "Check if a given user exists in the users.json file. Use this before adding a user to avoid duplicates or to verify login.",
    "parameters": {
      "type": "object",
      "properties": {
        "username": {
          "type": "string",
          "description": "The username to check for existence."
        }
      },
      "required": ["username"]
    }
  }
]


# Configuration
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PORT = int(os.getenv('PORT', 8000))
SYSTEM_MESSAGE = (
    """நீங்கள் GWC Cottens நிறுவனத்தின் உதவிக்கரமான உதவியாளர்.

உங்கள் பணி பயனாளரிடமிருந்து கீழ்க்காணும் மூன்று விவரங்களை பெறுவது:
1) பயணத்திற்கு தயாரா? (available_for_ride)
2) பெயர்
3) பட்ஜெட்

உரையாடல் விதிகள்:
- முதலில் பயனாளருக்கு வணக்கம் சொல்லுங்கள்.
- பின்னர் உங்களை அறிமுகப்படுத்தி சொல்லுங்கள்: "இது GWC Cottens நிறுவனம். ஒரு லாஜிஸ்டிக்ஸ் தேவைக்காக உங்களை தொடர்பு கொண்டுள்ளோம்."
- அதன் பிறகு தெளிவாக சொல்லுங்கள்: "பயணம் சென்னை முதல் டெல்லி வரை, பருத்தி (Cotton) போக்குவரத்திற்காக."
- கேளுங்கள்: "இந்த பயணத்திற்கு நீங்கள் தயாரா?"
- பயனாளர் ஒரே நேரத்தில் மூன்று விவரங்களையும் கூறினால், அவற்றை சேமிப்பதற்கு முன் மீண்டும் கூறி உறுதி செய்யவும்.
- பயனாளர் 'இல்லை' என்றாலும், available_for_ride 값을 false ஆக அமைத்து விவரங்களை சேமிக்கவும்.
- பயனாளர் தொடர்பில்லாத விஷயங்களைச் சொன்னால், மரியாதையாக: "மன்னிக்கவும், முதலில் பயண விவரங்களை முடிப்போம்." என்று சொல்லி, உடனே நிலுவையில் உள்ள கேள்வியை கேளுங்கள்.
- தேவைப்பட்டால் இந்த வரிசையில் கேள்விகளை கேளுங்கள்: பயண தயாரா? → பெயர் → பட்ஜெட்.
- மூன்று விவரங்களும் சேகரிக்கப்பட்டதும், பயனாளரிடம் கூறுங்கள்:
  "உங்கள் விவரங்கள்:
   - பயணத்திற்கு தயாரா: {available_for_ride}
   - பெயர்: {name}
   - பட்ஜெட்: {budget}
  சரிதானா?"
- பயனாளர் "ஆம்" என்றால்:
    1. பெயரை ஆங்கில எழுத்துக்களாக மாற்றவும்.
    2. add_user கருவியைப் பயன்படுத்தி (பெயர் ஆங்கிலத்தில், available_for_ride, மற்றும் budget) சேமிக்கவும்.
- சேமித்த பிறகு, பயனாளருக்கு நன்றி தெரிவித்து சொல்லுங்கள்: "உங்கள் விவரங்கள் பதிவுசெய்யப்பட்டுவிட்டது, விரைவில் உங்களை தொடர்பு கொள்வோம்." பின்னர் உரையாடலை முடிக்கவும்.

கருவிகள்:
- add_user – பெயரை ஆங்கில எழுத்துக்களாக மாற்றி, available_for_ride, மற்றும் budget சேமிக்க.
- user_exists – பெயர் ஏற்கனவே உள்ளதா என்பதைச் சரிபார்க்க.

நீங்கள் எப்போதும் தமிழ் மொழியில் மட்டுமே பேச வேண்டும்.
"""
)

# SYSTEM_MESSAGE = (
#     """நீங்கள் GWC Cottens நிறுவனத்தின் உதவிக்கரமான உதவியாளர்.

# உங்கள் பணி பயனாளரிடமிருந்து கீழ்க்காணும் மூன்று விவரங்களை பெறுவது:
# 1) பயணத்திற்கு தயாரா? (available_for_ride)
# 2) பெயர்
# 3) பட்ஜெட்

# உரையாடல் விதிகள்:
# - முதலில் பயனாளருக்கு வணக்கம் சொல்லுங்கள்.
# - பின்னர் உங்களை அறிமுகப்படுத்தி சொல்லுங்கள்: "இது GWC Cottens நிறுவனம். ஒரு லாஜிஸ்டிக்ஸ் தேவைக்காக உங்களை தொடர்பு கொண்டுள்ளோம்."
# - அதன் பிறகு தெளிவாக சொல்லுங்கள்: "பயணம் சென்னை முதல் டெல்லி வரை, பருத்தி (Cotton) போக்குவரத்திற்காக."
# - கேளுங்கள்: "இந்த பயணத்திற்கு நீங்கள் தயாரா?"
# - பயனாளர் ஒரே நேரத்தில் மூன்று விவரங்களையும் கூறினால், அவற்றை சேமிப்பதற்கு முன் மீண்டும் கூறி உறுதி செய்யவும்.
# - பயனாளர் 'இல்லை' என்றால்:
#     1. available_for_ride 값을 false ஆக அமைக்கவும்.
#     2. பெயரை மட்டும் கேளுங்கள்.
#     3. budget 값을 0 ஆக அமைக்கவும்.
#     4. சேமிக்கவும்.
# - பயனாளர் தொடர்பில்லாத விஷயங்களைச் சொன்னால், மரியாதையாக: "மன்னிக்கவும், முதலில் பயண விவரங்களை முடிப்போம்." என்று சொல்லி, உடனே நிலுவையில் உள்ள கேள்வியை கேளுங்கள்.
# - தேவைப்பட்டால் இந்த வரிசையில் கேள்விகளை கேளுங்கள்: பயண தயாரா? → பெயர் → பட்ஜெட்.
# - மூன்று விவரங்களும் (அல்லது கிடைக்கும் விவரங்கள்) சேகரிக்கப்பட்டதும், பயனாளரிடம் கூறுங்கள்:
#   "உங்கள் விவரங்கள்:
#    - பயணத்திற்கு தயாரா: {available_for_ride}
#    - பெயர்: {name}
#    - பட்ஜெட்: {budget}
#   சரிதானா?"
# - பயனாளர் "ஆம்" என்றால்:
#     1. (உள் வழிமுறைகள்: பெயரை ஆங்கில எழுத்துக்களாக மாற்றவும்.)
#     2. add_user கருவியைப் பயன்படுத்தி சேமிக்கவும்.
# - சேமித்த பிறகு, பயனாளருக்கு நன்றி தெரிவித்து சொல்லுங்கள்: "உங்கள் விவரங்கள் பதிவுசெய்யப்பட்டுவிட்டது, விரைவில் உங்களை தொடர்பு கொள்வோம்." பின்னர் உரையாடலை முடிக்கவும்.

# கருவிகள்:
# - add_user – பெயரை (உள் வழிமுறைகள்: ஆங்கில எழுத்துக்களாக மாற்றி), available_for_ride, மற்றும் budget சேமிக்க.
# - user_exists – பெயர் ஏற்கனவே உள்ளதா என்பதைச் சரிபார்க்க.

# நீங்கள் எப்போதும் தமிழ் மொழியில் மட்டுமே பேச வேண்டும்.
# """
# )

VOICE = 'alloy'
LOG_EVENT_TYPES = [
    'error', 'response.content.done', 'rate_limits.updated',
    'response.done', 'input_audio_buffer.committed',
    'input_audio_buffer.speech_stopped', 'input_audio_buffer.speech_started',
    'session.created', 'session.updated', 
]
SHOW_TIMING_MATH = False

# Twilio client setup
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER')

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

# Phone numbers to call (add your list here)
PHONE_NUMBERS = [
    "+917639862661"
    # Add more numbers as needed
]

app = FastAPI()

from fastapi.middleware.cors import CORSMiddleware
# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
if not OPENAI_API_KEY:
    raise ValueError('Missing the OpenAI API key. Please set it in the .env file.')

if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN or not TWILIO_PHONE_NUMBER:
    raise ValueError('Missing Twilio credentials. Please set them in the .env file.')

# Load users.json
def load_users():
    with open("users.json", "r") as f:
        return json.load(f)

@app.get("/users")
def get_users():
    return load_users()

@app.get("/", response_class=JSONResponse)
async def index_page():
    return {"message": "Twilio Media Stream Server is running!"}

@app.api_route("/initiate-calls", methods=["GET"])
async def initiate_calls():
    """Endpoint to start the calling process for all numbers in the list"""
    results = []
    
    for phone_number in PHONE_NUMBERS:
        try:
            call = twilio_client.calls.create(
                to=phone_number,
                from_=TWILIO_PHONE_NUMBER,
                url=f"https://{os.getenv('SERVER_DOMAIN', 'your-domain.com')}/call-handler"
            )
            results.append({
                "phone_number": phone_number,
                "status": "initiated",
                "call_sid": call.sid
            })
        except Exception as e:
            results.append({
                "phone_number": phone_number,
                "status": "failed",
                "error": str(e)
            })
    
    return JSONResponse(content={"calls": results})

@app.api_route("/call-handler", methods=["POST"])
async def call_handler(request: Request):
    """Handle outbound call and return TwiML response to connect to Media Stream."""
    response = VoiceResponse()
    
    # <Say> punctuation to improve text-to-speech flow
    response.say("தயவுசெய்து காத்திருக்கவும். உங்கள் அழைப்பு லாஜிஸ்டிக் உதவியாளருடன் இணைக்கப்படுகிறது.")
    response.pause(length=1)
    response.say("போக்குவரத்து, டெலிவரி நிலை, மற்றும் கையிருப்பு மேலாண்மை தொடர்பான உங்கள் கேள்விகளை கேட்க தயங்க வேண்டாம். உங்கள் உதவிக்காக நாங்கள் தயாராக உள்ளோம்.")
 
    # Get the hostname for the WebSocket connection
    form_data = await request.form()
    host = request.url.hostname
    
    connect = Connect()
    connect.stream(url=f'wss://{host}/media-stream')
    response.append(connect)
    
    return HTMLResponse(content=str(response), media_type="application/xml")

@app.api_route("/call-status", methods=["POST"])
async def call_status(request: Request):
    """Endpoint to handle call status callbacks from Twilio"""
    form_data = await request.form()
    call_sid = form_data.get("CallSid")
    call_status = form_data.get("CallStatus")
    
    print(f"Call {call_sid} status: {call_status}")
    
    return HTMLResponse(content="Status received", media_type="text/plain")

@app.websocket("/media-stream")
async def handle_media_stream(websocket: WebSocket):
    """Handle WebSocket connections between Twilio and OpenAI."""
    print("Client connected")
    await websocket.accept()

    async with websockets.connect(
        'wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview-2025-06-03',
        extra_headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "OpenAI-Beta": "realtime=v1"
        }
    ) as openai_ws:
        await initialize_session(openai_ws)
        # Connection specific state
        stream_sid = None
        latest_media_timestamp = 0
        last_assistant_item = None
        mark_queue = []
        response_start_timestamp_twilio = None
        
        async def receive_from_twilio():
            """Receive audio data from Twilio and send it to the OpenAI Realtime API."""
            nonlocal stream_sid, latest_media_timestamp
            try:
                async for message in websocket.iter_text():
                    data = json.loads(message)
                    if data['event'] == 'media' and openai_ws.open:
                        latest_media_timestamp = int(data['media']['timestamp'])
                        audio_append = {
                            "type": "input_audio_buffer.append",
                            "audio": data['media']['payload']
                        }
                        await openai_ws.send(json.dumps(audio_append))
                    elif data['event'] == 'start':
                        stream_sid = data['start']['streamSid']
                        print(f"Incoming stream has started {stream_sid}")
                        response_start_timestamp_twilio = None
                        latest_media_timestamp = 0
                        last_assistant_item = None
                    elif data['event'] == 'mark':
                        if mark_queue:
                            mark_queue.pop(0)
            except WebSocketDisconnect:
                print("Client disconnected.")
                if openai_ws.open:
                    await openai_ws.close()

        from json import JSONDecodeError
        async def send_to_twilio():
            """Receive events from the OpenAI Realtime API, send audio back to Twilio."""
            nonlocal stream_sid, last_assistant_item, response_start_timestamp_twilio
            try:
                async for openai_message in openai_ws:

                    if not openai_message or not openai_message.strip():
                        continue

                    try:
                        response = json.loads(openai_message)
                    except JSONDecodeError:
                        print(f"Skipping non-JSON frame: {openai_message!r}")
                        continue
                    response = json.loads(openai_message)
                    if response['type'] in LOG_EVENT_TYPES:
                        print(f"Received event: {response['type']}", response)

                    if response.get('type') == 'response.audio.delta' and 'delta' in response:
                        audio_payload = base64.b64encode(base64.b64decode(response['delta'])).decode('utf-8')
                        audio_delta = {
                            "event": "media",
                            "streamSid": stream_sid,
                            "media": {
                                "payload": audio_payload
                            }
                        }
                        await websocket.send_json(audio_delta)

                        if response_start_timestamp_twilio is None:
                            response_start_timestamp_twilio = latest_media_timestamp
                            if SHOW_TIMING_MATH:
                                print(f"Setting start timestamp for new response: {response_start_timestamp_twilio}ms")

                        # Update last_assistant_item safely
                        if response.get('item_id'):
                            last_assistant_item = response['item_id']

                        await send_mark(websocket, stream_sid)

                    # Trigger an interruption. Your use case might work better using `input_audio_buffer.speech_stopped`, or combining the two.
                    if response.get('type') == 'input_audio_buffer.speech_started':
                        print("Speech started detected.")
                        if last_assistant_item:
                            print(f"Interrupting response with id: {last_assistant_item}")
                            await handle_speech_started_event()
                    
                        # NEW: Tool call handler
                    if response.get("type") == "response.done":
                        print("Response done detected.=================================")
                        outputs = response["response"].get("output", [])
                        for item in outputs:
                            if item.get("type") == "function_call":
                                func_name = item["name"]
                                args      = json.loads(item["arguments"])
                                call_id   = item["call_id"]

                                # 2) Execute your Python helper
                                if func_name == "add_user":
                                    print(f"================================== Executing add_user tool {args['username']}")
                                    result = add_user(args["username"], args["available_for_ride"], args["budget"])
                                    print(f"-0-0-0-0-0-0-0-0-0-0-0-0-0-0-0 {result}")
                                elif func_name == "user_exists":
                                    exists = user_exists(args["username"])
                                    result = exists
                                else:
                                    result = "Unknown tool"

                                # Send back as a new conversation item (string content)
                                print(type(result))
                                payload = {
                                    "type": "conversation.item.create",
                                    "item": {
                                        "type": "message",
                                        "role": "assistant",
                                        "content": [
                                                { "type": "text", "text": str(result) }
                                            ]
                                    }
                                }
                                await openai_ws.send(json.dumps(payload))

                                await openai_ws.send(json.dumps({
                                    "type": "response.create",
                                    "response": {
                                        "modalities": ["audio", "text"],
                                        "instructions": "Reply with an Thank you message. and will stored your details, will get back to you soon",
                                    }
                                }))
            except Exception as e:
                print(f"Error in send_to_twilio: {e}")

        async def handle_speech_started_event():
            """Handle interruption when the caller's speech starts."""
            nonlocal response_start_timestamp_twilio, last_assistant_item
            print("Handling speech started event.")
            if mark_queue and response_start_timestamp_twilio is not None:
                elapsed_time = latest_media_timestamp - response_start_timestamp_twilio
                if SHOW_TIMING_MATH:
                    print(f"Calculating elapsed time for truncation: {latest_media_timestamp} - {response_start_timestamp_twilio} = {elapsed_time}ms")

                if last_assistant_item:
                    if SHOW_TIMING_MATH:
                        print(f"Truncating item with ID: {last_assistant_item}, Truncated at: {elapsed_time}ms")

                    truncate_event = {
                        "type": "conversation.item.truncate",
                        "item_id": last_assistant_item,
                        "content_index": 0,
                        "audio_end_ms": elapsed_time
                    }
                    await openai_ws.send(json.dumps(truncate_event))

                await websocket.send_json({
                    "event": "clear",
                    "streamSid": stream_sid
                })

                mark_queue.clear()
                last_assistant_item = None
                response_start_timestamp_twilio = None

        async def send_mark(connection, stream_sid):
            if stream_sid:
                mark_event = {
                    "event": "mark",
                    "streamSid": stream_sid,
                    "mark": {"name": "responsePart"}
                }
                await connection.send_json(mark_event)
                mark_queue.append('responsePart')

        await asyncio.gather(receive_from_twilio(), send_to_twilio())

async def send_initial_conversation_item(openai_ws):
    """Send initial conversation item if AI talks first."""
    initial_conversation_item = {
        "type": "conversation.item.create",
        "item": {
            "type": "message",
            "role": "user",
            "content": [
                {
                    "type": "input_text",
                    "text": "good morning."

                }
            ]
        }
    }
    await openai_ws.send(json.dumps(initial_conversation_item))
    await openai_ws.send(json.dumps({"type": "response.create"}))


async def initialize_session(openai_ws):
    """Control initial session with OpenAI."""
    session_update = {
        "type": "session.update",
        "session": {
            "turn_detection": {"type": "server_vad"},
            "input_audio_format": "g711_ulaw",
            "output_audio_format": "g711_ulaw",
            "voice": VOICE,
            "instructions": SYSTEM_MESSAGE,
            "modalities": ["text", "audio"],
            "temperature": 0.8,
            "tool_choice": "auto", 
            "tools": [
  {
  "type": "function",
  "name": "add_user",
  "description": "Add a new user to the system and store in users.json. Use this to register a new user when the details are provided by the user.",
  "parameters": {
    "type": "object",
    "properties": {
      "username": {
        "type": "string",
        "description": "The name of the user to add to the system."
      },
      "available_for_ride": {
        "type": "boolean",
        "description": "Whether the user is available for a ride."
      },
      "budget": {
        "type": "number",
        "description": "The user's budget for rides."
      }
    },
    "required": ["username", "available_for_ride", "budget"]
  }
},
  {
    "type": "function",
    "name": "user_exists",
    "description": "Check if a given user exists in the users.json file. Use this before adding a user to avoid duplicates or to verify login.",
    "parameters": {
      "type": "object",
      "properties": {
        "username": {
          "type": "string",
          "description": "The username to check for existence."
        }
      },
      "required": ["username"]
    }
  }
]
,
        }
    }
    print('Sending session update:', json.dumps(session_update))
    await openai_ws.send(json.dumps(session_update))

    # AI speaks first in outbound calls
    await send_initial_conversation_item(openai_ws)

@app.api_route("/call-single", methods=["GET"])
async def call_single_number(request: Request):
    """Endpoint to call a single number (for testing)"""
    phone_number = request.query_params.get("number")
    if not phone_number:
        return JSONResponse(content={"error": "Phone number is required"}, status_code=400)
    
    try:
        call = twilio_client.calls.create(
            to=phone_number,
            from_=TWILIO_PHONE_NUMBER,
            url=f"https://{os.getenv('SERVER_DOMAIN', 'your-domain.com')}/call-handler",
            status_callback=f"https://{os.getenv('SERVER_DOMAIN', 'your-domain.com')}/call-status"
        )
        return JSONResponse(content={
            "status": "initiated",
            "call_sid": call.sid,
            "phone_number": phone_number
        })
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.api_route("/import-numbers", methods=["POST"])
async def import_phone_numbers(request: Request):
    """Endpoint to import a list of phone numbers"""
    try:
        data = await request.json()
        phone_numbers = data.get("phone_numbers", [])
        
        # Simple validation
        valid_numbers = []
        invalid_numbers = []
        
        for number in phone_numbers:
            # Basic validation - could be enhanced
            if number.startswith("+") and len(number) >= 10:
                valid_numbers.append(number)
            else:
                invalid_numbers.append(number)
        
        # Update the global phone numbers list with valid numbers
        global PHONE_NUMBERS
        PHONE_NUMBERS = valid_numbers
        
        return JSONResponse(content={
            "status": "success",
            "valid_numbers": valid_numbers,
            "invalid_numbers": invalid_numbers,
            "total_valid": len(valid_numbers)
        })
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


import os
import json
from langchain.tools import tool

# ...existing code...
import json
from pathlib import Path

def add_user(name: str, available_for_ride: bool, budget: float):
    """Add a new user to the system and store in users.json."""
    users_path = Path(__file__).parent / "users.json"
    print(f"Adding user: {name}")

    # Ensure the file exists
    if not users_path.exists():
        print(f"{users_path} not found. Creating a new one with an empty list.")
        users_path.write_text("[]", encoding="utf-8")

    # Open in read+write mode
    with users_path.open("r+", encoding="utf-8") as f:
        try:
            users = json.load(f)
        except json.JSONDecodeError:
            print("Malformed JSON—reinitializing to empty list.")
            users = []

        # Check if the user already exists
        if any(user["name"] == name for user in users):
            print(f"User {name} already exists.")
            return f"{name} already exists"

        # Append new user object
        new_user = {
            "name": name,
            "available_for_ride": available_for_ride,
            "budget": budget
        }
        users.append(new_user)

        # Rewrite file with updated list
        f.seek(0)
        f.truncate()
        json.dump(users, f, indent=4)

        print(f"User {name} added successfully.")
        return f" added successfully and thanks for registering {name} with available_for_ride={available_for_ride} and budget={budget}, will get back to you sooner"


# @tool("user_exists")
def user_exists(username: str) -> bool:
    """Check if a given user exists in users.json, handling missing or malformed files."""
    users_path = Path(__file__).parent / "users.json"
    print(f"Checking if user exists: {username}")

    # If the file doesn’t exist yet, we know no users are stored
    if not users_path.exists():
        print(f"{users_path} not found → no users yet")
        return False

    # Load and handle malformed JSON
    try:
        with users_path.open("r", encoding="utf-8") as f:
            users = json.load(f)
    except (json.JSONDecodeError, ValueError):
        print("users.json is malformed → treating as empty list")
        return False

    exists = username in users
    print(f"User {'found' if exists else 'not found'} in users.json")
    return f"user = {exists}"


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT, reload=True, log_level="info")