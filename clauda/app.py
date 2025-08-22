import os
import json
import base64
import asyncio
import websockets
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.websockets import WebSocketDisconnect
from dotenv import load_dotenv

load_dotenv()

# Configuration
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PORT = int(os.getenv('PORT', 8000))
SYSTEM_MESSAGE = (
    "You are a helpful and bubbly AI assistant who loves to chat about "
    "anything the user is interested in and is prepared to offer them facts. "
    "You have a penchant for dad jokes, owl jokes, and rickrolling – subtly. "
    "Always stay positive, but work in a joke when appropriate."
)
VOICE = 'alloy'
LOG_EVENT_TYPES = [
    'error', 'response.content.done', 'rate_limits.updated',
    'response.done', 'input_audio_buffer.committed',
    'input_audio_buffer.speech_stopped', 'input_audio_buffer.speech_started',
    'session.created'
]
SHOW_TIMING_MATH = False

app = FastAPI()

# Create a directory for static files if it doesn't exist
os.makedirs("static", exist_ok=True)

# Mount static files directory
app.mount("/static", StaticFiles(directory="static"), name="static")

# Create HTML interface for browser testing
@app.get("/", response_class=HTMLResponse)
async def index_page():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>OpenAI Voice Chat</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                max-width: 800px;
                margin: 0 auto;
                padding: 20px;
            }
            h1 {
                color: #333;
            }
            #status {
                margin: 20px 0;
                padding: 10px;
                background-color: #f0f0f0;
                border-radius: 5px;
            }
            #transcript {
                margin: 20px 0;
                padding: 10px;
                background-color: #f9f9f9;
                border-radius: 5px;
                min-height: 200px;
                max-height: 400px;
                overflow-y: auto;
            }
            .user {
                color: #0066cc;
                margin-bottom: 10px;
            }
            .assistant {
                color: #009933;
                margin-bottom: 10px;
            }
            button {
                padding: 10px 20px;
                margin: 5px;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-weight: bold;
            }
            #startButton {
                background-color: #4CAF50;
                color: white;
            }
            #stopButton {
                background-color: #f44336;
                color: white;
            }
        </style>
    </head>
    <body>
        <h1>OpenAI Voice Chat</h1>
        <div id="status">Status: Disconnected</div>
        
        <div>
            <button id="startButton">Start Recording</button>
            <button id="stopButton" disabled>Stop Recording</button>
        </div>
        
        <h2>Conversation</h2>
        <div id="transcript"></div>
        
        <script>
            let socket;
            let mediaRecorder;
            let audioContext;
            let audioWorkletNode;
            let stream;
            let isConnected = false;
            let isRecording = false;
            
            const statusEl = document.getElementById('status');
            const transcriptEl = document.getElementById('transcript');
            const startButton = document.getElementById('startButton');
            const stopButton = document.getElementById('stopButton');
            
            // Connect to WebSocket
            async function connectWebSocket() {
                try {
                    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                    const wsUrl = `${protocol}//${window.location.host}/media-stream`;
                    socket = new WebSocket(wsUrl);
                    
                    socket.onopen = function(e) {
                        isConnected = true;
                        statusEl.textContent = 'Status: Connected to WebSocket';
                        startButton.disabled = false;
                    };
                    
                    socket.onmessage = function(event) {
                        handleServerMessage(JSON.parse(event.data));
                    };
                    
                    socket.onclose = function(event) {
                        isConnected = false;
                        statusEl.textContent = 'Status: Disconnected';
                        stopRecording();
                        startButton.disabled = false;
                        stopButton.disabled = true;
                    };
                    
                    socket.onerror = function(error) {
                        console.error('WebSocket Error:', error);
                        statusEl.textContent = 'Status: Error connecting to WebSocket';
                    };
                } catch (error) {
                    console.error('Error:', error);
                    statusEl.textContent = 'Status: Error connecting to WebSocket';
                }
            }
            
            // Handle received messages from the server
            async function handleServerMessage(data) {
                if (data.event === 'transcript') {
                    // Display transcript
                    if (data.role === 'user') {
                        addMessage('user', data.text);
                    } else if (data.role === 'assistant') {
                        addMessage('assistant', data.text);
                    }
                } else if (data.event === 'audio') {
                        // Play raw PCM audio from the assistant
                        playPCM16Audio(data.payload);
                    

                } else if (data.event === 'error') {
                    console.error('Server error:', data.message);
                    statusEl.textContent = 'Status: Error - ' + data.message;
                }
            }
            
            // Add message to the transcript
            function addMessage(role, text) {
                const messageEl = document.createElement('div');
                messageEl.className = role;
                messageEl.textContent = `${role === 'user' ? 'You' : 'Assistant'}: ${text}`;
                transcriptEl.appendChild(messageEl);
                transcriptEl.scrollTop = transcriptEl.scrollHeight;
            }

                        // Add this function to play PCM16 audio
            async function playPCM16Audio(base64Data) {
                try {
                    // Convert base64 to array buffer
                    const binaryString = atob(base64Data);
                    const len = binaryString.length;
                    const bytes = new Uint8Array(len);
                    for (let i = 0; i < len; i++) {
                        bytes[i] = binaryString.charCodeAt(i);
                    }
                    
                    // Convert to Int16Array (PCM16 format)
                    const int16Array = new Int16Array(bytes.buffer);
                    
                    // Create audio context (use the one we already have if possible)
                    const ctx = audioContext || new AudioContext({ sampleRate: 16000 });
                    
                    // Create audio buffer (mono channel, 16kHz sample rate)
                    const audioBuffer = ctx.createBuffer(1, int16Array.length, 16000);
                    
                    // Get channel data (Float32Array)
                    const channelData = audioBuffer.getChannelData(0);
                    
                    // Convert from Int16 to Float32 (required by Web Audio API)
                    for (let i = 0; i < int16Array.length; i++) {
                        // Scale from int16 range (-32768 to 32767) to float32 range (-1.0 to 1.0)
                        channelData[i] = int16Array[i] / 32768.0;
                    }
                    
                    // Play the audio
                    const source = ctx.createBufferSource();
                    source.buffer = audioBuffer;
                    source.connect(ctx.destination);
                    source.start(0);
                    
                } catch (error) {
                    console.error('Error playing audio:', error);
                }
            }
            
            // Start recording
            async function startRecording() {
                if (!isConnected) {
                    await connectWebSocket();
                    return;
                }
                
                try {
                    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                    audioContext = new AudioContext({ sampleRate: 16000 });
                    
                    // Create media recorder
                    mediaRecorder = new MediaRecorder(stream);
                    
                    mediaRecorder.ondataavailable = async function(event) {
                        if (event.data.size > 0 && socket.readyState === WebSocket.OPEN) {
                            const arrayBuffer = await event.data.arrayBuffer();
                            const audioData = arrayBufferToBase64(arrayBuffer);
                            
                            // Send audio data to server
                            socket.send(JSON.stringify({
                                event: 'media',
                                media: {
                                    payload: audioData
                                }
                            }));
                        }
                    };
                    
                    mediaRecorder.start(100); // Collect 100ms chunks
                    isRecording = true;
                    statusEl.textContent = 'Status: Recording...';
                    startButton.disabled = true;
                    stopButton.disabled = false;
                    
                    // Send start event
                    socket.send(JSON.stringify({
                        event: 'start'
                    }));
                    
                    addMessage('system', 'Recording started. Speak now...');
                } catch (error) {
                    console.error('Error starting recording:', error);
                    statusEl.textContent = 'Status: Error starting recording';
                }
            }
            
            // Stop recording
            function stopRecording() {
                if (mediaRecorder && isRecording) {
                    mediaRecorder.stop();
                    isRecording = false;
                    
                    if (stream) {
                        stream.getTracks().forEach(track => track.stop());
                    }
                    
                    if (audioContext) {
                        audioContext.close();
                    }
                    
                    statusEl.textContent = 'Status: Recording stopped';
                    startButton.disabled = false;
                    stopButton.disabled = true;
                    
                    addMessage('system', 'Recording stopped');
                }
            }
            
            // Convert ArrayBuffer to Base64
            function arrayBufferToBase64(buffer) {
                let binary = '';
                const bytes = new Uint8Array(buffer);
                const len = bytes.byteLength;
                for (let i = 0; i < len; i++) {
                    binary += String.fromCharCode(bytes[i]);
                }
                return btoa(binary);
            }
            
            // Event Listeners
            startButton.addEventListener('click', startRecording);
            stopButton.addEventListener('click', stopRecording);
            
            // Initialize connection
            connectWebSocket();
        </script>
    </body>
    </html>
    """

@app.websocket("/media-stream")
async def handle_media_stream(websocket: WebSocket):
    """Handle WebSocket connections between browser and OpenAI."""
    print("Client connected")
    await websocket.accept()

    async with websockets.connect(
        'wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview-2024-10-01',
        additional_headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "OpenAI-Beta": "realtime=v1"
        }
    ) as openai_ws:
        await initialize_session(openai_ws)

        # Connection specific state
        last_assistant_item = None
        response_text = ""
        
        async def receive_from_browser():
            """Receive audio data from browser and send it to the OpenAI Realtime API."""
            try:
                async for message in websocket.iter_text():
                    data = json.loads(message)
                    # if data['event'] == 'media' and openai_ws.open:
                    # Option 1: Check if the connection is not closed
                    if data['event'] == 'media' and not openai_ws.close:
                        audio_append = {
                            "type": "input_audio_buffer.append",
                            "audio": data['media']['payload']
                        }
                        await openai_ws.send(json.dumps(audio_append))
                    elif data['event'] == 'start':
                        print("Incoming stream has started")
                        last_assistant_item = None
                        response_text = ""
            except WebSocketDisconnect:
                print("Client disconnected.")
                if openai_ws.open:
                    await openai_ws.close()

        async def send_to_browser():
            """Receive events from the OpenAI Realtime API, send audio and transcript back to browser."""
            nonlocal last_assistant_item, response_text
            try:
                async for openai_message in openai_ws:
                    response = json.loads(openai_message)
                    if response['type'] in LOG_EVENT_TYPES:
                        print(f"Received event: {response['type']}", response)

                    # Handle audio response
                    if response.get('type') == 'response.audio.delta' and 'delta' in response:
                        audio_payload = response['delta']
                        await websocket.send_json({
                            "event": "audio",
                            "payload": audio_payload
                        })

                        # Update last_assistant_item 
                        if response.get('item_id'):
                            last_assistant_item = response['item_id']

                    # Handle text response
                    if response.get('type') == 'response.content.delta' and 'delta' in response:
                        if 'text' in response['delta']:
                            text_delta = response['delta']['text']
                            response_text += text_delta
                            await websocket.send_json({
                                "event": "transcript",
                                "role": "assistant",
                                "text": response_text
                            })

                    # Handle user transcript
                    if response.get('type') == 'content.text.delta' and 'delta' in response:
                        text_delta = response['delta']['text']
                        await websocket.send_json({
                            "event": "transcript", 
                            "role": "user",
                            "text": text_delta
                        })

            except Exception as e:
                print(f"Error in send_to_browser: {e}")
                await websocket.send_json({
                    "event": "error",
                    "message": str(e)
                })

        await asyncio.gather(receive_from_browser(), send_to_browser())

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
                    "text": "Greet the user with 'Hello there! I am an AI voice assistant powered by OpenAI Realtime API. You can ask me for facts, jokes, or anything you can imagine. How can I help you?'"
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
            "input_audio_format": "pcm16",  # Changed from g711_ulaw to pcm_16khz for web browser compatibility
            "output_audio_format": "pcm16", # Changed from g711_ulaw to pcm_16khz for web browser compatibility
            "voice": VOICE,
            "instructions": SYSTEM_MESSAGE,
            "modalities": ["text", "audio"],
            "temperature": 0.8,
        }
    }
    print('Sending session update:', json.dumps(session_update))
    await openai_ws.send(json.dumps(session_update))

    # Have the AI speak first
    await send_initial_conversation_item(openai_ws)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="localhost", port=PORT)