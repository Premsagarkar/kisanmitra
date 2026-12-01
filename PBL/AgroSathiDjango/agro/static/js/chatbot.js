// KisanMitra Chatbot / Smart Assistant Client JS

document.addEventListener('DOMContentLoaded', () => {
  const chatForm = document.getElementById('chatForm');
  const chatWindow = document.getElementById('chatWindow');
  const chatMessage = document.getElementById('chatMessage');
  const chatImage = document.getElementById('chatImage');
  const voiceBtn = document.getElementById('voiceBtn');
  const typingIndicator = document.getElementById('typingIndicator');
  const imagePreview = document.getElementById('imagePreview');
  const chatSendBtn = document.getElementById('chatSendBtn');
  const askAgainBtn = document.getElementById('askAgainBtn');
  const speakLastBtn = document.getElementById('speakLastBtn');
  const clearChatBtn = document.getElementById('clearChatBtn');
  const chatApiStatus = document.getElementById('chatApiStatus');

  let lastResponseText = "";
  let currentAudio = null;

  // Autoscroll to bottom
  const scrollToBottom = () => {
    chatWindow.scrollTop = chatWindow.scrollHeight;
  };
  scrollToBottom();

  // Helper to show/hide indicator
  const setTyping = (isTyping) => {
    if (typingIndicator) {
      typingIndicator.style.display = isTyping ? 'flex' : 'none';
      scrollToBottom();
    }
  };

  // Image upload preview
  if (chatImage) {
    chatImage.addEventListener('change', () => {
      const file = chatImage.files[0];
      if (file) {
        const reader = new FileReader();
        reader.onload = (e) => {
          imagePreview.innerHTML = `
            <div class="position-relative d-inline-block border p-1 rounded bg-white">
              <img src="${e.target.result}" style="max-height: 80px; border-radius: var(--radius-sm);">
              <button type="button" class="btn btn-sm btn-danger position-absolute top-0 end-0 translate-middle-y px-1 rounded-circle" id="clearImagePreviewBtn" style="font-size: 0.6rem;">&times;</button>
            </div>
          `;
          document.getElementById('clearImagePreviewBtn').addEventListener('click', () => {
            chatImage.value = '';
            imagePreview.innerHTML = '';
          });
        };
        reader.readAsDataURL(file);
      }
    });
  }

  // Play base64 audio
  const playAudioB64 = (base64String) => {
    if (!base64String) return;
    try {
      if (currentAudio) {
        currentAudio.pause();
      }
      const audioUrl = `data:audio/mp3;base64,${base64String}`;
      currentAudio = new Audio(audioUrl);
      currentAudio.play();
    } catch (e) {
      console.log('Error playing audio:', e);
    }
  };

  // Handle Form Submission
  if (chatForm) {
    chatForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const text = chatMessage.value.trim();
      const hasImage = chatImage && chatImage.files.length > 0;

      if (!text && !hasImage) return;

      // Add user message bubble
      const userMsgRow = document.createElement('div');
      userMsgRow.className = 'msg-row user';
      
      let innerHTML = `
        <div class="msg-avatar">
          <i class="fas fa-user"></i>
        </div>
        <div class="msg-bubble">
          ${text ? `<div class="msg-text">${text}</div>` : ''}
      `;
      
      if (hasImage) {
        const file = chatImage.files[0];
        const imgUrl = URL.createObjectURL(file);
        innerHTML += `<img src="${imgUrl}" style="max-width: 100%; max-height: 180px; border-radius: var(--radius-sm); margin-top: 5px;">`;
      }
      
      innerHTML += `</div>`;
      userMsgRow.innerHTML = innerHTML;
      chatWindow.appendChild(userMsgRow);
      
      // Clear inputs
      chatMessage.value = '';
      if (chatImage) chatImage.value = '';
      imagePreview.innerHTML = '';
      scrollToBottom();

      // Show loader
      setTyping(true);

      // Build body form parameters
      const fd = new FormData();
      fd.append('message', text || '[Sent an image]');
      const csrf = document.querySelector('[name=csrfmiddlewaretoken]');
      if (csrf) fd.append('csrfmiddlewaretoken', csrf.value);
      if (hasImage) {
        fd.append('image', e.target.querySelector('#chatImage').files[0]);
      }

      fetch('/api/chat/', {
        method: 'POST',
        body: fd
      })
        .then(res => {
          if (res.ok) return res.json();
          throw new Error('API Error');
        })
        .then(data => {
          setTyping(false);
          
          if (data && data.reply) {
            lastResponseText = data.reply;
            
            // Add bot message bubble
            const botMsgRow = document.createElement('div');
            botMsgRow.className = 'msg-row bot';
            botMsgRow.innerHTML = `
              <div class="msg-avatar">
                <i class="fas fa-robot text-success"></i>
              </div>
              <div class="msg-bubble">
                <div class="msg-text">${data.reply.replace(/\n/g, '<br>')}</div>
                <button type="button" class="btn btn-sm btn-link text-muted float-end chat-play-voice-btn" style="padding:0; margin-left: 10px;" title="Listen">
                  <i class="fas fa-volume-up"></i>
                </button>
              </div>
            `;
            chatWindow.appendChild(botMsgRow);
            scrollToBottom();
            
            // Audio play
            if (data.audio) {
              playAudioB64(data.audio);
            }

            // Register play listener on bubble button
            botMsgRow.querySelector('.chat-play-voice-btn').addEventListener('click', () => {
              if (data.audio) {
                playAudioB64(data.audio);
              } else {
                speakTextHTML5(data.reply);
              }
            });
          }
        })
        .catch(err => {
          setTyping(false);
          const errorRow = document.createElement('div');
          errorMsg = 'Error connecting to Smart Assistant backend. Please check details.';
          errorRow.className = 'msg-row bot';
          errorRow.innerHTML = `
            <div class="msg-avatar"><i class="fas fa-robot text-danger"></i></div>
            <div class="msg-bubble bg-danger-subtle text-danger">${errorMsg}</div>
          `;
          chatWindow.appendChild(errorRow);
          scrollToBottom();
        });
    });
  }

  // HTML5 Web Speech Synthesis Fallback
  const speakTextHTML5 = (text) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = window.AGRO_LANG || 'en';
      window.speechSynthesis.speak(u);
    }
  };

  // Speak Last response
  if (speakLastBtn) {
    speakLastBtn.addEventListener('click', () => {
      if (lastResponseText) {
        // Request dynamic TTS from backend
        fetch('/api/tts/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '')
          },
          body: JSON.stringify({ text: lastResponseText, language: window.AGRO_LANG || 'en' })
        })
          .then(res => res.json())
          .then(data => {
            if (data && data.audio) {
              playAudioB64(data.audio);
            } else {
              speakTextHTML5(lastResponseText);
            }
          })
          .catch(e => speakTextHTML5(lastResponseText));
      }
    });
  }

  // Ask Again
  if (askAgainBtn) {
    askAgainBtn.addEventListener('click', () => {
      if (lastResponseText) {
        chatMessage.value = 'Explain further: ' + lastResponseText.substring(0, 40) + '...';
        chatMessage.focus();
      }
    });
  }

  // Voice recognition microphone recording integration
  if (voiceBtn) {
    let recognizing = false;
    let recognition = null;

    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = window.AGRO_LANG === 'hi' ? 'hi-IN' : (window.AGRO_LANG === 'mr' ? 'mr-IN' : (window.AGRO_LANG === 'kn' ? 'kn-IN' : (window.AGRO_LANG === 'te' ? 'te-IN' : 'en-US')));

      recognition.onstart = () => {
        recognizing = true;
        voiceBtn.innerHTML = '<i class="fas fa-microphone-slash text-danger"></i>';
      };

      recognition.onerror = (e) => {
        console.log('Voice recognition error:', e.error);
        recognizing = false;
        voiceBtn.innerHTML = '<i class="fas fa-microphone"></i>';
      };

      recognition.onend = () => {
        recognizing = false;
        voiceBtn.innerHTML = '<i class="fas fa-microphone"></i>';
      };

      recognition.onresult = (e) => {
        const transcript = e.results[0][0].transcript;
        if (chatMessage && transcript) {
          chatMessage.value = transcript;
        }
      };
    }

    voiceBtn.addEventListener('click', () => {
      if (!recognition) {
        alert('Web Speech API is not supported in this browser. Please type your message.');
        return;
      }
      if (recognizing) {
        recognition.stop();
      } else {
        recognition.start();
      }
    });
  }

  // Clear chats
  if (clearChatBtn) {
    clearChatBtn.addEventListener('click', () => {
      if (confirm('Clear chat window and reload?')) {
        chatWindow.innerHTML = `
          <div class="msg-row bot">
            <div class="msg-avatar"><i class="fas fa-robot text-success"></i></div>
            <div class="msg-bubble">Window cleared. Click New Chat to start fresh.</div>
          </div>
        `;
      }
    });
  }
});