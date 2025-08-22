// static/js/main.js
document.addEventListener('DOMContentLoaded', () => {
    // DOM elements
    const startBtn = document.getElementById('startBtn');
    const stopBtn = document.getElementById('stopBtn');
    const sendTextBtn = document.getElementById('sendTextBtn');
    const textInput = document.getElementById('textInput');
    const voiceSelect = document.getElementById('voiceSelect');
    const conversationDisplay = document.getElementById('conversation-display');
    const statusIndicator = document.getElementById('status');

    // Audio context and recorder variables
    let audioContext;
    let mediaRecorder;
    let audioChunks = [];
    let socket = io();
    let isRecording = false;
    let audioElement = new Audio();

    // Connect to WebSocket server
    socket.on('connect', () => {
        updateStatus('இணைக்கப்பட்டது | Connected');
    });

    socket.on('disconnect', () => {
        updateStatus('துண்டிக்கப்பட்டது | Disconnected');
    });

    // Handle transcript from server
    socket.on('transcript', (data) => {
        addMessage('user', data.text);
        updateStatus('பதிலளிக்கிறது | Responding...');
    });

    // Handle audio response from server
    socket.on('audio_response', (data) => {
        // Display assistant's response text
        addMessage('assistant', data.text);

        // Play audio response
        const audioBlob = new Blob([Uint8Array.from(atob(data.audio), c => c.charCodeAt(0))], { type: 'audio/mp3' });
        const audioUrl = URL.createObjectURL(audioBlob);
        audioElement.src = audioUrl;
        audioElement.play();
        updateStatus('தயார் | Ready');
    });

    // Handle errors from server
    socket.on('error', (data) => {
        updateStatus(`பிழை | Error: ${data.message}`);
        console.error(data.message);
    });

    // Voice style change handler
    socket.on('voice_changed', (data) => {
        updateStatus(`குரல் வகை மாற்றப்பட்டது | Voice changed to: ${data.voice}`);
    });

    // Start recording button
    startBtn.addEventListener('click', async () => {
        try {
            // Initialize audio context
            audioContext = new (window.AudioContext || window.webkitAudioContext)();
            
            // Get user media stream
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            
            // Initialize media recorder
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];
            
            // Collect audio data
            mediaRecorder.addEventListener('dataavailable', (event) => {
                audioChunks.push(event.data);
            });
            
            // When recording stops, send data to server
            mediaRecorder.addEventListener('stop', async () => {
                const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
                
                // Convert blob to array buffer for sending to server
                const arrayBuffer = await audioBlob.arrayBuffer();
                socket.emit('audio_data', new Uint8Array(arrayBuffer));
                
                updateStatus('செயலாக்குகிறது | Processing...');
            });
            
            // Start recording
            mediaRecorder.start();
            isRecording = true;
            
            // Update UI
            startBtn.disabled = true;
            stopBtn.disabled = false;
            updateStatus('பதிவு செய்கிறது | Recording...');
            
        } catch (error) {
            console.error('Error starting recording:', error);
            updateStatus(`பிழை | Error: ${error.message}`);
        }
    });

    // Stop recording button
    stopBtn.addEventListener('click', () => {
        if (mediaRecorder && isRecording) {
            mediaRecorder.stop();
            isRecording = false;
            
            // Update UI
            startBtn.disabled = false;
            stopBtn.disabled = true;
        }
    });

    // Send text input button
    sendTextBtn.addEventListener('click', () => {
        sendTextMessage();
    });

    // Also send message on Enter key
    textInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendTextMessage();
        }
    });

    // Voice style selection
    voiceSelect.addEventListener('change', () => {
        const selectedVoice = voiceSelect.value;
        socket.emit('change_voice', { voice: selectedVoice });
    });

    // Function to send text message
    function sendTextMessage() {
        const text = textInput.value.trim();
        if (text) {
            socket.emit('text_input', { 
                text: text,
                voice: voiceSelect.value
            });
            addMessage('user', text);
            textInput.value = '';
            updateStatus('பதிலளிக்கிறது | Responding...');
        }
    }

    // Function to add message to conversation display
    function addMessage(role, text) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}-message`;
        
        const contentParagraph = document.createElement('p');
        contentParagraph.textContent = text;
        
        messageDiv.appendChild(contentParagraph);
        conversationDisplay.appendChild(messageDiv);
        
        // Scroll to bottom
        conversationDisplay.scrollTop = conversationDisplay.scrollHeight;
    }

    // Function to update status indicator
    function updateStatus(message) {
        statusIndicator.textContent = message;
    }

    // Enable Tamil keyboard input functionality
    // Add Tamil character mapping
    const tamilCharMap = {
        'a': 'அ', 'A': 'ஆ', 'i': 'இ', 'I': 'ஈ', 'u': 'உ', 'U': 'ஊ',
        'e': 'எ', 'E': 'ஏ', 'o': 'ஒ', 'O': 'ஓ', 'q': 'ஔ',
        'k': 'க்', 'g': 'க்', 'c': 'ச்', 's': 'ஸ்', 'j': 'ஜ்', 'S': 'ஷ்',
        't': 'ட்', 'd': 'ட்', 'N': 'ண்', 'T': 'த்', 'D': 'த்', 'n': 'ந்',
        'p': 'ப்', 'b': 'ப்', 'm': 'ம்', 'y': 'ய்', 'r': 'ர்', 'l': 'ல்',
        'v': 'வ்', 'w': 'வ்', 'L': 'ள்', 'R': 'ழ்', 'z': 'ழ்'
    };

    // Enable users to type in Tamil using English keyboard with transliteration
    function setupTamilTransliteration() {
        textInput.addEventListener('input', (e) => {
            // This is a simplified implementation
            // A full Tamil transliteration would be more complex
            // Consider integrating a Tamil transliteration library for production use
        });
    }

    // Initialize Tamil transliteration
    setupTamilTransliteration();
});