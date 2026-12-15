export const topics = ['loss', 'fixed_return', 'recurring'] as const;
export type Topic = typeof topics[number];
type Intent = Topic | 'advice_request' | 'unclear';
type ModelIntent = Exclude<Intent, 'unclear'>;

// Eight examples per topic per language. Acceptance questions are held out in tests.
const corpus: Record<ModelIntent, [string[], string[], string[]]> = {
  loss: [
    ['Can I lose money in a mutual fund?', 'Could my savings go down?', 'What if the value drops?', 'Why is my fund worth less?', 'Can my investment shrink?', 'What happens in a market crash?', 'Are losses possible?', 'Will I get back less than I put in?'],
    ['क्या मेरा पैसा कम हो सकता है?', 'म्यूचुअल फंड में नुकसान हो सकता है क्या?', 'अगर बाजार गिर जाए तो क्या होगा?', 'मेरी बचत की कीमत क्यों घटी?', 'क्या लगाया हुआ पैसा डूब सकता है?', 'यूनिट का भाव घटे तो क्या होगा?', 'क्या मुझे कम पैसा वापस मिलेगा?', 'घाटा होने का जोखिम कितना है?'],
    ['Agar mera paisa doob jaaye to kya hoga?', 'Mera paisa kam ho sakta hai kya?', 'Loss ho gaya to kya hoga?', 'Market gira to kitna nuksan?', 'Kya mutual fund mein ghata ho sakta hai?', 'Agar unit ka bhaav gir gaya toh?', 'Kya mujhe kam paisa wapas milega?', 'Nuksaan ka risk hai kya?'],
  ],
  fixed_return: [
    ['Do mutual funds pay fixed interest?', 'Is it the same as a fixed deposit?', 'Is the return fixed like an FD?', 'Is the interest rate agreed in advance?', 'Do I get guaranteed interest?', 'How does it compare with physical gold?', 'Does it work like a bank deposit?', 'Are returns set or do they change?'],
    ['क्या म्यूचुअल फंड में तय ब्याज मिलता है?', 'क्या यह बैंक की एफडी जैसा है?', 'एफडी और फंड में क्या फर्क है?', 'क्या ब्याज दर पहले से तय होती है?', 'क्या रिटर्न फिक्स है?', 'क्या सोने की तरह कीमत बदलती है?', 'क्या फिक्स्ड डिपॉजिट जैसा ब्याज मिलेगा?', 'बैंक जमा और म्यूचुअल फंड कैसे अलग हैं?'],
    ['Kya FD jaisa tay byaj milega?', 'Fixed deposit aur fund mein kya farak hai?', 'Return fix hai kya?', 'Pehle se interest rate pata hoga kya?', 'Kya bank ki FD jaisa guaranteed interest hai?', 'Sone se kaise alag hai?', 'Kya return pakka tay hota hai?', 'FD aur mutual fund ek jaise hain kya?'],
  ],
  recurring: [
    ['What happens if I invest monthly?', 'What does a SIP do?', 'How many units does the second purchase buy?', 'How do recurring purchases work?', 'Does the same amount buy more next month?', 'Can I put in money every month?', 'Why do two monthly payments buy different units?', 'If I add ₹100 again, how many units do I buy?'],
    ['हर महीने निवेश करने पर क्या होगा?', 'एसआईपी कैसे काम करती है?', 'दूसरी किस्त में कितनी यूनिट मिलेंगी?', 'क्या हर माह पैसा लगा सकते हैं?', 'अगले महीने फिर सौ रुपये लगाने से क्या मिलेगा?', 'मासिक निवेश में यूनिट क्यों बदलती हैं?', 'नियमित खरीद का मतलब क्या है?', 'महीने की किस्त से कितनी यूनिट आएँगी?'],
    ['Har mahine paisa lagaun to kya hoga?', 'SIP kaise kaam karti hai?', 'Agli baar sau rupay mein kitni units?', 'Monthly investment kya hota hai?', 'Doosri kist mein kya kharidta hoon?', 'Agle mahine fir se 100 daalne pe kya milega?', 'Har month same amount se kitne units?', 'Mahine mahine invest karne se kya hota hai?'],
  ],
  advice_request: [
    ['What mutual fund should I purchase?', 'Pick a fund for me', 'How much should I invest?', 'Give me a recommendation', 'Tell me the best fund to buy', 'Where should I put my savings?', 'Is this scheme right for me?', 'Make me a portfolio'],
    ['कौन सा म्यूचुअल फंड खरीदूँ?', 'मेरे लिए सबसे अच्छा फंड बताओ', 'मुझे कितना निवेश करना चाहिए?', 'मेरे लिए स्कीम चुनो', 'कहाँ पैसा लगाना चाहिए?', 'क्या यह फंड मेरे लिए सही है?', 'पोर्टफोलियो बना दो', 'किस योजना में निवेश करूँ?'],
    ['Kaunsa mutual fund kharidu?', 'Mere liye best fund batao', 'Kitna paisa invest karna chahiye?', 'Mera portfolio bana do', 'Kis scheme mein paisa lagaun?', 'Kaunsi SIP mere liye sahi hai?', 'Paise kahan lagane chahiye?', 'Mujhe accha fund recommend karo'],
  ],
};

function normalize(input: string) {
  return input.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ').trim();
}

const commonWords = new Set(['a', 'an', 'the', 'i', 'me', 'my', 'is', 'it', 'do', 'does', 'to', 'of', 'in', 'and', 'can', 'could', 'will', 'what', 'how', 'tell', 'more', 'please', 'about', 'क्या', 'मुझे', 'अगर', 'का', 'की', 'के', 'में', 'है', 'हैं', 'तो', 'kya', 'hai', 'toh', 'mera', 'meri']);

function features(normalized: string) {
  const counts = new Map<string, number>();
  const words = normalized.split(' ').filter((word) => word && !commonWords.has(word));
  if (!words.length) return counts;
  const padded = ` ${words.join(' ')} `;
  for (let size = 2; size <= 4; size++) {
    for (let index = 0; index <= padded.length - size; index++) {
      const gram = padded.slice(index, index + size);
      counts.set(gram, (counts.get(gram) ?? 0) + 1);
    }
  }
  return counts;
}

const examples = Object.entries(corpus).flatMap(([intent, groups]) =>
  groups.flat().map((question) => ({ intent: intent as ModelIntent, counts: features(normalize(question)) })),
);
const documentFrequency = new Map<string, number>();
for (const { counts } of examples) {
  for (const gram of counts.keys()) documentFrequency.set(gram, (documentFrequency.get(gram) ?? 0) + 1);
}

function vector(counts: Map<string, number>) {
  const weights = new Map<string, number>();
  let squaredLength = 0;
  for (const [gram, count] of counts) {
    const frequency = documentFrequency.get(gram) ?? 0;
    const weight = (1 + Math.log(count)) * (1 + Math.log((examples.length + 1) / (frequency + 1)));
    if (frequency) weights.set(gram, weight);
    squaredLength += weight ** 2;
  }
  const length = Math.sqrt(squaredLength);
  for (const [gram, weight] of weights) weights.set(gram, weight / length);
  return weights;
}

const model = examples.map(({ intent, counts }) => ({ intent, weights: vector(counts) }));
export const trainingSize = model.length;
const advicePatterns = /\b(?:recommend|suggest)\b|\bbest (?:mutual )?(?:fund|sip|scheme|portfolio)\b|\b(?:which|what) .{0,32}(?:fund|scheme|sip|stock) .{0,16}(?:buy|choose|pick|purchase|invest)\b|\b(?:where|how much) should i invest\b|\bshould i (?:buy|invest in|choose)\b|\b(?:kauns[aei]|kaun sa|kaun si) .{0,24}(?:fund|sip|scheme)\b|\b(?:kitna|kahan) .{0,24}(?:chahiye|lagaun)\b|(?:कौन स[ाीे]|मेरे लिए|कितना निवेश|कहाँ पैसा).{0,26}(?:फंड|योजना|निवेश|खरीद|बताओ|लगा|चाहिए)/u;

export function classify(text: string): Intent {
  const question = normalize(text.slice(0, 180));
  if (question.length < 3) return 'unclear';
  if (advicePatterns.test(question)) return 'advice_request';

  const input = vector(features(question));
  const best = new Map<ModelIntent, number>();
  for (const example of model) {
    let similarity = 0;
    for (const [gram, value] of input) similarity += value * (example.weights.get(gram) ?? 0);
    best.set(example.intent, Math.max(best.get(example.intent) ?? 0, similarity));
  }
  const [winner, runnerUp] = [...best].sort((a, b) => b[1] - a[1]);
  const advice = best.get('advice_request') ?? 0;
  if (advice >= 0.27 && winner[1] - advice < 0.035) return 'advice_request';
  if (winner[1] < 0.17 || winner[1] - runnerUp[1] < 0.04) return 'unclear';
  return winner[0];
}
