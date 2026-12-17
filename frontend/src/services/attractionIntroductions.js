import { reactive } from "vue";
// Longer editorial introductions. Unlisted and newly added sights keep their
// complete catalog descriptions, including any longer source-provided text.
export const attractionIntroductions = {
  "Eiffel Tower": [
    "艾菲爾鐵塔是巴黎最具辨識度的地標之一，鐵構造在城市天際線中形成鮮明輪廓，與塞納河岸、橋梁及周邊公園一起構成經典的巴黎風景。從不同距離欣賞，可以感受整體比例，也能近看交錯的鋼鐵結構。即使不登塔，沿著河岸散步、尋找喜歡的拍攝角度，也能體驗這座地標與城市生活的連結。",
    "The Eiffel Tower is one of Paris’s most recognisable landmarks. Its iron framework stands out against the skyline, framed by the Seine, bridges and nearby parkland. From a distance, the whole silhouette defines the view; closer up, the interlacing structure becomes the focus. A riverside walk offers different perspectives and a sense of the tower’s place in everyday Paris, even without going up.",
  ],
  "Louvre Museum": [
    "羅浮宮由歷史宮殿轉變為大型博物館，館藏橫跨不同文明與藝術時期，從古代文物、雕塑到繪畫，都能找到值得停留欣賞的主題。這裡的魅力不只在於知名作品，宮殿建築、展廳空間與作品之間的關係，也讓參觀本身成為一段藝術與歷史交織的體驗。適合依自己的興趣慢慢探索，而不只是逐一尋找熱門展品。",
    "The Louvre occupies a historic palace and brings together collections from many civilisations and artistic periods, including antiquities, sculpture and painting. Its appeal extends beyond the best-known works: the palace architecture and changing gallery spaces are part of the experience. Exploring a theme that interests you can reveal connections between the art, its history and the building around it.",
  ],
  Montmartre: [
    "蒙馬特以丘陵街道、藝術氛圍與聖心堂周邊景觀著稱，與巴黎寬闊大道呈現不同的街區表情。穿過巷弄、階梯與小廣場，可以感受街道轉折帶來的視角變化，也能留意沿途店家、咖啡館與建築細節。這裡適合把步調放慢，以散步認識街區，而不是只在單一地標前短暫停留。",
    "Montmartre is known for its hillside streets, artistic atmosphere and the area around the Sacré-Cœur. Lanes, steps and small squares give it a different character from Paris’s broad avenues. Walking reveals changing views, cafés, shops and architectural details along the way. Its neighbourhood atmosphere rewards a slower visit rather than a single stop at a landmark.",
  ],
  "Musée d'Orsay": [
    "奧賽博物館由舊火車站改建，將十九世紀藝術館藏與原有車站空間結合，建築本身也是參觀的亮點。走進不同展區，可以從繪畫與雕塑認識藝術表現的變化，再回到開闊的館內空間，感受歷史建築轉為美術館的特色。對喜歡藝術、建築，或希望安排一段室內文化行程的旅客而言，是值得深入停留的景點。",
    "The Musée d’Orsay brings nineteenth-century art into a former railway station, making the building itself an essential part of the visit. Paintings and sculpture offer different approaches to the period’s art, while the spacious former station provides a striking setting. It is a rewarding stop for travellers interested in art, architecture or an unhurried indoor cultural visit.",
  ],
  "Notre-Dame de Paris": [
    "巴黎聖母院位於西堤島，是巴黎重要的哥德式建築地標。教堂外觀、石雕與周邊塞納河景觀，讓這裡同時具備宗教、歷史與城市風景的意義。從島上街道走向河岸，可以從不同角度欣賞建築與城市的關係；喜歡歷史建築的旅客，也能把它作為認識巴黎舊城區的起點。",
    "Notre-Dame de Paris stands on the Île de la Cité and is a major Gothic landmark. Its exterior, stonework and setting by the Seine bring together religious heritage, history and the city’s landscape. Walking between the island’s streets and riverbanks reveals different perspectives on the cathedral and makes it a natural starting point for exploring historic Paris.",
  ],
  "Jardin du Luxembourg": [
    "盧森堡公園結合庭園、池塘與林蔭步道，呈現巴黎城市生活中較為悠閒的一面。園內不同區域的景觀與休憩空間，適合慢慢散步、觀察季節變化，也能在連續參觀博物館或探索街區之後稍作休息。比起密集打卡，這裡更適合留一段沒有太多安排的時間，享受庭園與日常生活交會的氣氛。",
    "The Jardin du Luxembourg combines gardens, a pond and tree-lined paths with a quieter side of Parisian life. Its landscaped areas and places to rest invite a gentle walk and time to notice the seasons. Between museum visits or neighbourhood explorations, it offers space for an unhurried pause and a glimpse of the city’s everyday rhythm.",
  ],
  "Arc de Triomphe": [
    "凱旋門位於戴高樂廣場，是巴黎重要的紀念建築與城市地標。厚重的建築量體、雕刻細節與向外延伸的城市軸線，讓它不只是拍照背景，也適合從歷史與都市空間的角度欣賞。參觀時可以先觀察建築外觀，再依自己的興趣決定是否登台，從較高視角感受巴黎街道的排列與尺度。",
    "The Arc de Triomphe is both a commemorative monument and a prominent Paris landmark on Place Charles de Gaulle. Its scale, sculptural details and position among radiating avenues make it interesting as architecture and as part of the city’s layout. Exploring the exterior and, if you choose, the terrace offers different ways to appreciate the monument and its setting.",
  ],
  "Sainte-Chapelle": [
    "聖禮拜堂以高聳彩繪玻璃窗與哥德式建築細節聞名，室內光線與玻璃色彩共同營造出鮮明的視覺體驗。與大型教堂相比，這裡適合把注意力放在較細緻的觀察，例如窗面圖像、色彩層次與建築結構之間的關係。可搭配西堤島周邊散步，安排一段以歷史建築與藝術為主題的行程。",
    "Sainte-Chapelle is known for its tall stained-glass windows and Gothic details. Light and colour shape the interior experience, inviting close attention to the imagery, layers of glass and surrounding architecture. It is a place for careful observation rather than a hurried walk-through, and fits naturally into an exploration of the Île de la Cité’s art and historic buildings.",
  ],
  "Osaka Castle Park": [
    "大阪城公園以城郭、護城河與大片綠地為特色，將大阪的歷史地標與城市中的庭園景觀結合。沿著步道移動，可以欣賞城牆、河面與天守閣形成的不同畫面，感受城郭建築的尺度。這裡既適合對歷史文化有興趣的旅客，也適合想在市區安排戶外散步、拍照與放鬆時段的人。",
    "Osaka Castle Park combines a historic castle setting with moats, stone walls and extensive green space. Paths offer changing views of the water, fortifications and main tower, helping visitors appreciate the scale of the castle grounds. It suits both an interest in Osaka’s history and a relaxed outdoor walk with time for photography and a break from busier streets.",
  ],
  Dotonbori: [
    "道頓堀沿運河聚集醒目的招牌、餐廳與商店，是感受大阪熱鬧街景與飲食文化的代表街區。橋梁、河岸與密集的店家讓散步路線充滿變化，除了拍攝熟悉的招牌，也可以觀察巷弄中的小店與用餐選擇。適合把街景欣賞和美食探索放在同一段行程，依自己的喜好選擇停留方式。",
    "Dotonbori brings together bold signs, restaurants and shops along a canal, making it a lively introduction to Osaka’s streets and food culture. Bridges, waterside views and side streets provide more to explore than the familiar photo spots alone. It is well suited to combining a neighbourhood walk with a meal or a few food stops chosen around your interests.",
  ],
  "Kuromon Market": [
    "黑門市場以海鮮、生鮮與各式食物攤位聞名，透過市場街道可以觀察大阪的飲食日常。不同攤位呈現食材、料理與店家經營的多樣面貌，適合一邊散步、一邊認識自己感興趣的食物。即使不打算大吃一餐，也能從攤位陳列與街道氛圍，感受市場在城市生活中的角色。",
    "Kuromon Market is known for seafood, fresh produce and food stalls, offering a view of Osaka’s everyday food culture. The market streets bring together ingredients, prepared dishes and different styles of small business. Browsing is part of the experience: even without planning a full meal, the displays and atmosphere reveal the market’s role in city life.",
  ],
  Tsutenkaku: [
    "通天閣是新世界街區的代表高塔，周邊商店、餐廳與招牌共同形成帶有復古氣息的大阪街景。高塔讓人容易辨認街區的方向，而真正的探索也可以從周圍街道開始，觀察店家與建築之間的生活感。若有安排登塔觀景，還能把地面散步與高處欣賞城市分成兩種不同的體驗。",
    "Tsutenkaku is a landmark tower in Shinsekai, where shops, restaurants and signs create a nostalgic Osaka streetscape. The tower anchors the neighbourhood visually, but exploring the streets around it is an experience in its own right. A walk at ground level and an optional observation visit provide contrasting perspectives on this part of the city.",
  ],
  "Shitennō-ji": [
    "四天王寺是大阪歷史悠久的佛寺，以寺院建築與庭園提供不同於繁忙商業街區的文化風景。參觀時可以留意建築配置、步行空間與周圍環境的關係，放慢速度感受寺院氛圍。對喜歡歷史建築、宗教文化，或想在城市行程中穿插安靜散步的旅客而言，是適合細看與停留的地方。",
    "Shitennō-ji is a historic Buddhist temple whose buildings and gardens offer a quieter cultural setting within Osaka. A slower visit allows time to notice the arrangement of buildings, walking spaces and surrounding grounds. It is a rewarding stop for travellers interested in architecture or religious heritage, as well as those seeking a peaceful interlude in a city itinerary.",
  ],
  "Osaka Aquarium Kaiyukan": [
    "海遊館以環太平洋海洋生態為主題，透過不同展示空間呈現海洋環境與生物的多樣性。參觀的重點不只是快速看過各個展區，也可以花時間觀察水中生物的活動，以及展示如何連結不同的自然環境。這裡適合作為天保山周邊的主要室內行程，讓喜歡海洋生態的旅客慢慢探索。",
    "Osaka Aquarium Kaiyukan explores marine environments around the Pacific through a variety of exhibits. Beyond moving between displays, taking time to observe animal behaviour and the relationships between different environments adds depth to a visit. It works well as the main indoor stop around Tempozan for travellers interested in marine life.",
  ],
};
const sourcedIntroductions = reactive({});
const loaders = import.meta.glob(
  "../../../shared/attraction_descriptions/*.json",
);
const pending = new Map();
export function loadAttractionIntroductions(destinationId) {
  const id = String(destinationId);
  if (!pending.has(id)) {
    const load = loaders[`../../../shared/attraction_descriptions/${id}.json`];
    pending.set(
      id,
      load
        ? load()
            .then(({ default: records }) => {
              Object.assign(sourcedIntroductions, records);
            })
            .catch(() => {
              pending.delete(id);
            })
        : Promise.resolve(),
    );
  }
  return pending.get(id);
}
export function attractionIntroduction(place, locale = "zh-TW") {
  const source = sourcedIntroductions[place.introduction_key];
  const extracted = source?.[locale === "en" ? "en" : "zh"];
  if (extracted) return extracted;
  const longer =
    locale === "en" ? place.description_long_en : place.description_long;
  return (
    longer ||
    attractionIntroductions[place.name_en]?.[locale === "en" ? 1 : 0] ||
    place.description
  );
}
