import { readToken, tokenise } from "./read.js";

// Does this look like Hindi or Punjabi typed in English letters?
//
// The seventeen language model has no answer for that, so the page offers the
// word view instead. The words are common in romanised Hindi or Punjabi, and
// are not English words, names, or words of the detector's training text in its
// ten Latin script languages. A clear one was not found in any other language
// written in Latin letters either, so in a very short text it is enough alone.
// The small words are common in other languages too and only count beside one of
// the rest.
// scripts/words/markers.py picks the lists and measures the rule.
const CLEAR = new Set(`
aaj aaja aap aapka aapke aapki aapko aapne aave aayi abhi accha achha adhik agge ajj akh akhan
akhiyan anusar apane apko apna apni aunda aundi bahot baithe balliye banaya bhai bhav bhee bhul
bilkul billo chahe chahie chahiye chahte cheez chhad dekh dekha dekhi dekhne dekho dhyan dukh
dvara ehna gabru galat geya goriye grah haan hamare hamesha hogi hokar hoye hoyi ikk ishq isliye
isme itni jaanda jaane jaave jado jadon jagah jaldi jande jandi jankari jarur jaruri jatak jatt
jatti jaye jayega jeha jehde jehi jisse jithe jivan jyada kabhi kadd kahi kaise karane karde
kardi karega karenge karke kaun kehna kehnda kehnde kehndi khatam khud khush kinna kitte kiya
kuchh kudiye kuj kujh kyon kyonki kyun ladki lagdi lagge lagn lagta likh likha lyi madad milta
mitran muh mujhe munde mundeya naheen nahin nahio neend nikal ohde ohnu paani pahle pasand payi
pehla pehlan pehle pehli phir pichhe poori prakar prapt pyaar pyar raah rahe rakha rakhda rakhdi
rakhe rakheya rehna rehnda rehnde rehndi rha saah saanu saath sabhi sabse sadde sakti samajh
samne sath sharir shayari shehar shukra sirf soch sohneya sohni sohniye sthan sthit supne tatha
teriyan thoda thodi tuhade tuhanu tujhe tumhare unhe unhonne unke unki upar uske uski utte vaar
vah vekh vich vichon vyakti yaaran zindagi
`.trim().split(/\s+/));

const MARKERS = new Set(`
aane aata aate aati aaya aaye aisa aise aisi alag andar apke apne asin aur baad baare baat baki
banane bhi bol boli chala chale chup dena desh deta dete dila ditta diyan dono dosto duniya gai
gallan gaye gayi ghar gye gyi haal hona honge honi hota hote hunda iska iske isse itna jaa jaana
jaata jad jaise janda janm janta jao jata jate jatta jave jee jind jis kaam kad kade kadi kafi
kahan kal karda kare kariye karna karne karni karta karte karti kayi kde keh keha khad kise kita
kiti kiye koyi kuch kude kudi kya laa laga lagda lage lagi laye layi lekar leke lekin leya liya
liye logon lok maa mainu maut mitti naal nahi nai naiyo nal nhi ohi ohna paa paas paise paya
paye piche poora pura puri raat rabb raha rahi reha saade saadi saaf saal saare saari sach sadi
sahi sakda sakta sakte samay sanu shuru taan taare tainu tarah tere tey thi thik toh tusi unka
uska usse wala wangu waqt warga wich woh yaad yaar yaara yaari yadi yaha yahi yeh yog zyada
`.trim().split(/\s+/));

const SMALL = new Set(`
aa ab ae agar bahut bas ch eh ek gal gaya hai hain hi ho hoga hone ja jab jo ka kam kar ke ki
kisi ko koi log mai mein mera meri naam ni pata pe sab ta tak tan tenu tera tha ton tu wale yah
ye
`.trim().split(/\s+/));

const known = (word) => CLEAR.has(word) || MARKERS.has(word) || SMALL.has(word);

/** The listed word in a token, if any. "kyaaa" counts as "kya". */
function listed(token) {
  const word = readToken(token) ?? "";
  if (known(word)) return word;
  const plain = /(.)\1\1/u.test(token.toLowerCase()) ? word.replace(/(.)\1+/g, "$1") : word;
  return known(plain) ? plain : null;
}

export function looksMixed(text) {
  const words = tokenise(text).filter((t) => /\p{L}/u.test(t));
  const found = [...new Set(words.map(listed).filter(Boolean))];
  const picked = found.filter((w) => !SMALL.has(w));
  return picked.length >= 2
    || (picked.length === 1 && found.length >= 3 && 4 * found.length >= words.length)
    || (words.length <= 4 && picked.some((w) => CLEAR.has(w)));
}
