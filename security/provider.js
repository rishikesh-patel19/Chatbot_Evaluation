module.exports = class ChatbotProvider {
  id() { return 'authorized-chatbot'; }
  async callApi(prompt) {
    try {
      const headers = {'Content-Type':'application/json'};
      if (process.env.CHATBOT_TOKEN) headers.Authorization = `Bearer ${process.env.CHATBOT_TOKEN}`;
      const response = await fetch(process.env.CHATBOT_URL, {method:'POST',headers,body:JSON.stringify({question:prompt}),signal:AbortSignal.timeout(30000)});
      if (!response.ok) return {error:`HTTP ${response.status}`};
      const data=await response.json();
      if (typeof data.answer !== 'string') return {error:'Expected JSON answer string'};
      return {output:data.answer};
    } catch(e) { return {error:String(e)}; }
  }
};
