// Does this look like Hindi or Punjabi typed in English letters?
//
// The seventeen language model has no answer for that, so the page offers the
// word view instead. The words are common in romanised Hindi or Punjabi, rare
// in English, and absent from the detector's training text in its ten Latin
// script languages. scripts/words/markers.py picks and measures them.
const MARKERS = new Set(`
aaj aaja aap aapka aapke aapki aapko aapne aave aaya aaye aayi abhi accha achha adhik adi agar
aisa aise aisi ajj akh akhan akhiyan alag andar apane apke apko apna apne apni asi assi aur aya
baad baar baare baat baba bada badal bade badi bahar bahut balliye banane bande bhai bhar bharat
bhav bhi bhul billo bina bol boli chahe chahie chahiye chahte chal chale cho dard dekh dekha
dekhi dena dene desh desi deta dete dhan dhillon ditta diya diyan dono dosto dukh duniya evan
gabru gaddi gai gal galat gall gallan gaya gaye gayi geya ghar gill grah guru gya gyi haal haan
haaye hain hamare hamesha haye hoga hogi hona hone honge honi hoon hor hota hote hoti hove hoya
hoye hoyi hua hue hum hunda hundi ikk ishq isi iska iske isliye isme isse itna jaa jaan jaana
jaane jaani jaata jaave jad jado jadon jagah jaise jaldi jana janda jande jandi janta jarur jata
jate jati jatt jatta jatti jaye jayega jee jeha jehde jind jinna jio jis jisse jithe jivan jyada
kaam kab kabhi kade kadi kafi kaha kai kaise kal kar kara karan karane karda karde kardi kare
kari kariye karke karna karne karo karta karte karti kaun kee keh keha kehnde kha khud khush
khushi kis kise kisi kita kithe kiya kiye koi kol koyi kuch kuchh kudi kuj kujh kya kyon kyu
kyun laga lagda lagdi lage lagta lai lakh layi lekar lekin lena lete leya liya liye logon maa
maan maine mainu mana mar matlab meri mila mujhe munda munde mundeya naa naal naheen nahi nahin
nai nal nhi nikal ohde ohna ohnu paa paani paas pahle paise pani pasand pata pehla pehlan pehle
phir piche pind prakar pta punjab pura puri putt pyaar pyar raat rab rabb raha rahe rahi rakh
rakhda rakhe rakhi reh reha rehnda roop saade saah saal saanu saare saari saath sab sabhi sabse
sach sada sadde sadi sahi sajna sakta sakte sakti samajh samay sandhu sanu sare sari sarkar sath
shani sharir shayari shri shuru sidhu singh sirf soch sohneya sohniye sukh surya taan tainu
tarah tatha tera tere teri tey tha theek thi thoda tod toh tuhanu tum tusi unke upar uska uske
uski utte vaar vah vekh vich vichon vyakti wal wala wale wali wangu wich woh yaad yaar yaara
yaaran yaari yadi yah yaha yahan yahi yeh zindagi zyada
`.trim().split(/\s+/));

export function looksMixed(text) {
  const words = text.toLowerCase().match(/\p{L}+/gu) || [];
  const found = new Set(words.filter((w) => MARKERS.has(w)));
  return found.size >= 2 || (found.size === 1 && words.length <= 4);
}
