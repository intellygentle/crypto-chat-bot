// // crypto-chatbot/static/scripts.js
// // This file handles the user interaction on the webpage.

// document.addEventListener("DOMContentLoaded", () => {
//     const chatBox = document.getElementById("chat-box");
//     const userInput = document.getElementById("user-input");
//     const sendBtn = document.getElementById("send-btn");

//     // Initialize the Showdown converter
//     const converter = new showdown.Converter();

//     // Function to add a message to the chat box
//     function addMessage(message, sender) {
//         const messageElement = document.createElement("div");
//         messageElement.classList.add("message", sender === "user" ? "user-message" : "bot-message");
        
//         const p = document.createElement("p");

//         if (sender === "bot") {
//             // If the message is from the bot, convert Markdown to HTML
//             const html = converter.makeHtml(message);
//             p.innerHTML = html;
//         } else {
//             // If it's from the user, just display plain text
//             p.textContent = message;
//         }
        
//         messageElement.appendChild(p);
        
//         chatBox.appendChild(messageElement);
//         // Scroll to the bottom of the chat box
//         chatBox.scrollTop = chatBox.scrollHeight;
//     }

//     // Function to send a message to the backend
//     async function sendMessage() {
//         const message = userInput.value.trim();
//         if (message === "") return;

//         addMessage(message, "user");
//         userInput.value = "";

//         // Add a "thinking" indicator for the bot
//         addMessage("Thinking...", "bot");

//         try {
//             const response = await fetch("/send_message", {
//                 method: "POST",
//                 headers: {
//                     "Content-Type": "application/json",
//                 },
//                 body: JSON.stringify({ message: message }),
//             });

//             if (!response.ok) {
//                 throw new Error(`HTTP error! status: ${response.status}`);
//             }

//             const data = await response.json();

//             // Remove the "Thinking..." message
//             const thinkingMessage = chatBox.querySelector(".bot-message:last-child");
//             chatBox.removeChild(thinkingMessage);

//             addMessage(data.response, "bot");

//         } catch (error) {
//             console.error("Error sending message:", error);
//             addMessage("Sorry, something went wrong. Please try again.", "bot");
//         }
//     }

//     // Event listeners
//     sendBtn.addEventListener("click", sendMessage);
//     userInput.addEventListener("keypress", (event) => {
//         if (event.key === "Enter") {
//             sendMessage();
//         }
//     });
// });


// static/scripts.js
document.addEventListener("DOMContentLoaded", () => {
    const chatBox = document.getElementById("chat-box");
    const userInput = document.getElementById("user-input");
    const sendBtn = document.getElementById("send-btn");
    const projectSelect = document.getElementById("project-select");

    const converter = new showdown.Converter();

    function addMessage(message, sender) {
        const messageElement = document.createElement("div");
        messageElement.classList.add("message", sender === "user" ? "user-message" : "bot-message");
        const p = document.createElement("p");

        if (sender === "bot") {
            const html = converter.makeHtml(message);
            p.innerHTML = html;
        } else {
            p.textContent = message;
        }

        messageElement.appendChild(p);
        chatBox.appendChild(messageElement);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    async function sendMessage() {
        const message = userInput.value.trim();
        if (message === "") return;
        addMessage(message, "user");
        userInput.value = "";
        addMessage("Thinking...", "bot");

        const payload = { message };
        if (projectSelect && projectSelect.value) {
            payload.project = projectSelect.value;
        }

        try {
            const response = await fetch("/send_message", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            if (!response.ok) throw new Error(`HTTP error ${response.status}`);
            const data = await response.json();

            const thinkingMessage = chatBox.querySelector(".bot-message:last-child");
            if (thinkingMessage) thinkingMessage.remove();

            if (data.usePuter && data.prompt) {
                // Use Puter client-side fallback (browser)
                // Note: Puter client API expects (question, optional image/url). We pass prompt text.
                try {
                    puter.ai.chat(data.prompt).then(resp => {
                        addMessage(resp, "bot");
                    }).catch(err => {
                        addMessage("Puter fallback failed: " + String(err), "bot");
                    });
                } catch (e) {
                    addMessage("Puter fallback unavailable in this environment.", "bot");
                }
            } else if (data.response) {
                addMessage(data.response, "bot");
            } else {
                addMessage("No response from server.", "bot");
            }
        } catch (err) {
            console.error("Error:", err);
            addMessage("Sorry, something went wrong.", "bot");
        }
    }

    sendBtn.addEventListener("click", sendMessage);
    userInput.addEventListener("keypress", (e) => {
        if (e.key === "Enter") sendMessage();
    });
});
