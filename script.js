const cards = [
  {
    letter: "A a",
    word: "Apple",
    fileName: "Red_Apple.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Red_Apple.jpg",
    say: "A, a, apple. A says aaaa.",
  },
  {
    letter: "B b",
    word: "Ball",
    fileName: "Soccer_ball.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Soccer_ball.jpg",
    say: "B, b, ball. B says buh.",
  },
  {
    letter: "C c",
    word: "Cat",
    fileName: "Typical_cat.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Typical_cat.jpg",
    say: "C, c, cat. C says kuh.",
  },
  {
    letter: "D d",
    word: "Dog",
    fileName: "Dog_pic.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Dog_pic.jpg",
    say: "D, d, dog. D says duh.",
  },
  {
    letter: "E e",
    word: "Elephant",
    fileName: "Elephant.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Elephant.jpg",
    say: "E, e, elephant. E says eh.",
  },
  {
    letter: "F f",
    word: "Fish",
    fileName: "Fish_picture.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Fish_picture.jpg",
    say: "F, f, fish. F says fff.",
  },
  {
    letter: "G g",
    word: "Giraffe",
    fileName: "Giraffe.JPG",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Giraffe.JPG",
    say: "G, g, giraffe. G says guh.",
  },
  {
    letter: "H h",
    word: "Hat",
    fileName: "Hat_(51408223700).jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Hat_(51408223700).jpg",
    say: "H, h, hat. H says huh.",
  },
  {
    letter: "I i",
    word: "Ice cream",
    fileName: "Ice_cream_28.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Ice_cream_28.jpg",
    say: "I, i, ice cream. I says ih.",
  },
  {
    letter: "J j",
    word: "Juice",
    fileName: "Juice.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Juice.jpg",
    say: "J, j, juice. J says juh.",
  },
  {
    letter: "K k",
    word: "Kite",
    fileName: "Kite_(3809674995).jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Kite_(3809674995).jpg",
    say: "K, k, kite. K says kuh.",
  },
  {
    letter: "L l",
    word: "Lion",
    fileName: "Lion4.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Lion4.jpg",
    say: "L, l, lion. L says lll.",
  },
  {
    letter: "M m",
    word: "Moon",
    fileName: "Moon.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Moon.jpg",
    say: "M, m, moon. M says mmm.",
  },
  {
    letter: "N n",
    word: "Nest",
    fileName: "Bird_nest.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Bird_nest.jpg",
    say: "N, n, nest. N says nnn.",
  },
  {
    letter: "O o",
    word: "Orange",
    fileName: "Orange_Fruit.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Orange_Fruit.jpg",
    say: "O, o, orange. O says oh.",
  },
  {
    letter: "P p",
    word: "Penguin",
    fileName: "Emperor_penguins.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Emperor_penguins.jpg",
    say: "P, p, penguin. P says puh.",
  },
  {
    letter: "Q q",
    word: "Quail",
    fileName: "Quail.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Quail.jpg",
    say: "Q, q, quail. Q says kwuh.",
  },
  {
    letter: "R r",
    word: "Rabbit",
    fileName: "Rabbit_(514168503).jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Rabbit_(514168503).jpg",
    say: "R, r, rabbit. R says rrr.",
  },
  {
    letter: "S s",
    word: "Sun",
    fileName: "The_Sun.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:The_Sun.jpg",
    say: "S, s, sun. S says sss.",
  },
  {
    letter: "T t",
    word: "Tree",
    fileName: "Oak_Tree.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Oak_Tree.jpg",
    say: "T, t, tree. T says tuh.",
  },
  {
    letter: "U u",
    word: "Umbrella",
    fileName: "Umbrella_with_raindrops.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Umbrella_with_raindrops.jpg",
    say: "U, u, umbrella. U says uh.",
  },
  {
    letter: "V v",
    word: "Violin",
    fileName: "Violin.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Violin.jpg",
    say: "V, v, violin. V says vvv.",
  },
  {
    letter: "W w",
    word: "Whale",
    fileName: "GoM_Bryde's_Whale.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:GoM_Bryde's_Whale.jpg",
    say: "W, w, whale. W says wuh.",
  },
  {
    letter: "X x",
    word: "Xylophone",
    fileName: "Xylophone.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Xylophone.jpg",
    say: "X, x, xylophone. X says zyy.",
  },
  {
    letter: "Y y",
    word: "Yogurt",
    fileName: "Yogurt.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:Yogurt.jpg",
    say: "Y, y, yogurt. Y says yuh.",
  },
  {
    letter: "Z z",
    word: "Zebra",
    fileName: "00296_zebra.jpg",
    sourceUrl: "https://commons.wikimedia.org/wiki/File:00296_zebra.jpg",
    say: "Z, z, zebra. Z says zzz.",
  },
];

const letterEl = document.getElementById("letter");
const wordEl = document.getElementById("word");
const imageEl = document.getElementById("image");
const sayButton = document.getElementById("sayButton");
const card = document.querySelector(".phonics-card");
const alphabetStrip = document.getElementById("alphabetStrip");
const imageCaption = document.createElement("a");
const toggleSongButton = document.getElementById("toggleSong");
const songAudio = document.getElementById("songAudio");

imageCaption.className = "image-caption";
imageCaption.target = "_blank";
imageCaption.rel = "noopener noreferrer";
imageCaption.textContent = "Photo: Wikimedia Commons";

let index = 0;

const speechAvailable = "speechSynthesis" in window;

const buildImageUrl = (fileName) =>
  `https://commons.wikimedia.org/wiki/Special:FilePath/${encodeURIComponent(fileName)}`;

const renderImage = (cardData) => {
  const img = document.createElement("img");
  img.src = buildImageUrl(cardData.fileName);
  img.alt = cardData.word;
  img.loading = "lazy";
  img.decoding = "async";
  imageEl.innerHTML = "";
  imageEl.appendChild(img);
  imageCaption.href = cardData.sourceUrl;
  imageEl.appendChild(imageCaption);
};

const speakCard = (cardData) => {
  if (!speechAvailable) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(cardData.say);
  utterance.rate = 0.85;
  utterance.pitch = 1.25;
  utterance.lang = "en-US";
  const voices = window.speechSynthesis.getVoices();
  const preferred = [
    "Samantha",
    "Victoria",
    "Google US English",
    "Google UK English Female",
    "Microsoft Zira",
    "Ava",
    "Joanna",
  ];
  const sweetVoice =
    voices.find((voice) => preferred.some((name) => voice.name.includes(name))) ||
    voices.find((voice) => voice.lang && voice.lang.startsWith("en"));
  if (sweetVoice) {
    utterance.voice = sweetVoice;
  }
  window.speechSynthesis.speak(utterance);
};

const renderCard = () => {
  const cardData = cards[index];
  letterEl.textContent = cardData.letter;
  wordEl.textContent = cardData.word;
  imageEl.setAttribute("aria-label", cardData.word);
  renderImage(cardData);
  renderAlphabet(cardData.letter[0]);
  card.classList.remove("card-pop");
  void card.offsetWidth;
  card.classList.add("card-pop");
  speakCard(cardData);
};

const renderAlphabet = (activeLetter) => {
  alphabetStrip.innerHTML = "";
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
  letters.forEach((letter) => {
    const span = document.createElement("span");
    span.className = "alphabet-letter";
    span.textContent = letter;
    if (letter === activeLetter) {
      span.classList.add("active");
    }
    alphabetStrip.appendChild(span);
  });
};

const nextCard = () => {
  index = (index + 1) % cards.length;
  renderCard();
};

sayButton.addEventListener("click", () => {
  speakCard(cards[index]);
});

window.addEventListener("keydown", (event) => {
  if (event.key === "ArrowRight") {
    nextCard();
  }
});

const updateSongButton = () => {
  toggleSongButton.textContent = songAudio.paused ? "Play Song" : "Pause Song";
};

toggleSongButton.addEventListener("click", () => {
  if (songAudio.paused) {
    songAudio.play();
  } else {
    songAudio.pause();
  }
  updateSongButton();
});

songAudio.addEventListener("ended", updateSongButton);

if (speechAvailable) {
  window.speechSynthesis.addEventListener("voiceschanged", () => {
    speakCard(cards[index]);
  });
}

renderCard();
