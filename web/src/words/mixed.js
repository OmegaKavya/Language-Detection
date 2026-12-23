// Does this look like Hindi or Punjabi typed in English letters?
//
// The seventeen language model has no answer for that, so the page offers the
// word view instead. The words are common in romanised Hindi or Punjabi, rare
// in English, and absent from the detector's training text in its ten Latin
// script languages. A clear one was not found in English at all, nor in any
// other language written in Latin letters, so in a very short text it is
// enough alone.
// scripts/words/markers.py picks both lists and measures the rule.
const CLEAR = new Set(`
aaj aaja aap aapka aapke aapki aapko aapne aave aaya aayi abhi accha achha adhik akh akhan
akhiyan alag apane apko apna apne apni bahut balliye bhai bhar bhav bhul billo chahe chahie
chahiye chahte chale dard dekh dekha dekhi deta dosto dukh gabru gaddi galat geya grah haan
hamare hamesha hoga hogi hoye hoyi ikk ishq iske isliye isme jaane jaata jaave jad jado jadon
jagah jaise jaldi jande jandi jarur jatt jatta jatti jaye jayega jeha jehde jind jinna jisse
jithe jivan jyada kabhi kaise karane karde kardi karke kaun kehnde khatam khush khushi kithe
kiya kiye kuchh kuj kujh kyon kyun lagdi lagta lekar logon mainu matlab mujhe munde mundeya
naheen nahin nikal ohde ohna ohnu paani pahle pasand payi pehla pehlan pehle phir prakar pyaar
pyar rahe rakh rakhda rakhe rakhi rashi rehnda saah saanu saath sabhi sabse sach sadde sahi
sajna sakti samajh sarkar sath sharir shayari shri sirf soch sohneya sohniye sukh tainu tatha
theek thoda tuhanu unke upar uske uski utte vaar vah vekh vich vichon vyakti yaaran yah zindagi
`.trim().split(/\s+/));

const MARKERS = new Set(`
aaye adi agar aisa aise aisi ajj andar apke asi assi aur aya baad baar baare baat baba bada
badal bade badi bahar banane bande bani bharat bhi bina bol boli chal cho dena dene desh desi
dete dhan ditta diya diyan dono duniya evan gai gal gall gallan gaya gaye gayi ghar guru gya gye
gyi haal hain haye hona hone honge honi hoon hor hota hote hoti hove hoya hua hue hum hunda
hundi isi iska isse itna jaa jaan jaana jaani jana janda janta jata jate jati jee jio jis kaam
kab kade kadi kafi kaha kai kal kar kara karan karda kare kari kariye karna karne karo karta
karte karti kee keh keha kha khud kis kise kisi kita koi kol koyi kuch kudi kya kyu laga lagda
lage lagi lai lakh layi lekin lena lete leya liya liye maa maan maine mana mar meri mila munda
naa naal nahi nai nal nhi paa paas paise pani pata piche pind pta pura puri putt raat rab rabb
raha rahi raja reh reha roop saade saal saare saari sab sada sadi sakta sakte samay sanu sare
sari shani shuru surya taan tarah tera tere teri tey tha thi tod toh tum tusi uska wal wala wale
wali wangu wich woh yaad yaar yaara yaari yadi yaha yahan yahi yeh zyada
`.trim().split(/\s+/));

export function looksMixed(text) {
  const words = text.toLowerCase().match(/\p{L}+/gu) || [];
  const found = [...new Set(words.filter((w) => CLEAR.has(w) || MARKERS.has(w)))];
  return found.length >= 2 || (words.length <= 4 && found.some((w) => CLEAR.has(w)));
}
