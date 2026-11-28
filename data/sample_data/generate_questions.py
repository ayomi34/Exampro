"""
Generates data/sample_data/questions.json — a structured sample question bank
for ExamPro covering WAEC / NECO / UTME across multiple subjects.

Run manually with: python generate_questions.py
(The output JSON is committed, so the app does not need this script at runtime.)
"""
import json
import os
import random

random.seed(42)

QUESTIONS = []
_next_id = 1


def add(examination, subject, topic, text, options, correct, explanation,
        difficulty="Medium", year=2023, marks=1):
    global _next_id
    a, b, c, d = options
    QUESTIONS.append({
        "id": _next_id,
        "examination": examination,
        "subject": subject,
        "topic": topic,
        "question_text": text,
        "option_a": a, "option_b": b, "option_c": c, "option_d": d,
        "correct_answer": correct,
        "explanation": explanation,
        "difficulty": difficulty,
        "year": year,
        "image_path": None,
        "marks": marks,
    })
    _next_id += 1


# =====================================================================
# Hand-crafted core question pool (curated, original practice questions)
# =====================================================================

# ---------------- Mathematics -----------------
add("UTME", "Mathematics", "Algebra",
    "If 2x + 5 = 17, what is the value of x?",
    ["4", "5", "6", "7"], "C",
    "Subtract 5 from both sides: 2x = 12. Divide both sides by 2: x = 6.",
    "Easy", 2022)
add("UTME", "Mathematics", "Algebra",
    "Solve for y: 3(y - 2) = 15",
    ["5", "6", "7", "9"], "C",
    "Expand: 3y - 6 = 15, so 3y = 21, giving y = 7.",
    "Easy", 2021)
add("WAEC", "Mathematics", "Algebra",
    "Factorize completely: x² - 9",
    ["(x-3)(x-3)", "(x+3)(x-3)", "(x+9)(x-1)", "(x-9)(x+1)"], "B",
    "This is a difference of two squares: x² - 9 = (x+3)(x-3).",
    "Easy", 2022)
add("NECO", "Mathematics", "Quadratic Equations",
    "Find the roots of x² - 5x + 6 = 0",
    ["x = 2, 3", "x = -2, -3", "x = 1, 6", "x = -1, -6"], "A",
    "Factorizing gives (x-2)(x-3) = 0, so x = 2 or x = 3.",
    "Medium", 2023)
add("UTME", "Mathematics", "Simultaneous Equations",
    "Solve simultaneously: x + y = 10, x - y = 4",
    ["x=7, y=3", "x=6, y=4", "x=8, y=2", "x=5, y=5"], "A",
    "Adding both equations: 2x = 14, x = 7. Substituting gives y = 3.",
    "Medium", 2022)
add("WAEC", "Mathematics", "Mensuration",
    "Find the area of a circle with radius 7cm. (Take π = 22/7)",
    ["144cm²", "154cm²", "164cm²", "174cm²"], "B",
    "Area = πr² = 22/7 × 7 × 7 = 154cm².",
    "Easy", 2021)
add("NECO", "Mathematics", "Mensuration",
    "A rectangle has length 12cm and width 5cm. Find its perimeter.",
    ["17cm", "34cm", "60cm", "30cm"], "B",
    "Perimeter = 2(l + w) = 2(12 + 5) = 34cm.",
    "Easy", 2020)
add("UTME", "Mathematics", "Trigonometry",
    "Find the value of sin 30°.",
    ["0", "0.5", "1", "√3/2"], "B",
    "sin 30° is a standard trigonometric value equal to 0.5.",
    "Easy", 2023)
add("UTME", "Mathematics", "Trigonometry",
    "A ladder 10m long leans against a wall making an angle of 60° with the ground. How high up the wall does it reach? (sin60° = 0.866)",
    ["5.0m", "8.66m", "6.0m", "10m"], "B",
    "Height = 10 × sin60° = 10 × 0.866 = 8.66m.",
    "Hard", 2022)
add("WAEC", "Mathematics", "Indices & Logarithms",
    "Simplify: 2³ × 2⁴",
    ["2⁷", "2¹²", "4⁷", "2¹"], "A",
    "When multiplying powers with the same base, add the exponents: 2^(3+4) = 2⁷.",
    "Easy", 2021)
add("NECO", "Mathematics", "Number Bases",
    "Convert 1101₂ to base 10.",
    ["11", "12", "13", "14"], "C",
    "1101₂ = 1×8 + 1×4 + 0×2 + 1×1 = 8+4+0+1 = 13.",
    "Medium", 2022)
add("UTME", "Mathematics", "Statistics",
    "Find the mean of the numbers: 4, 8, 6, 10, 12",
    ["7", "8", "9", "10"], "B",
    "Mean = (4+8+6+10+12)/5 = 40/5 = 8.",
    "Easy", 2023)
add("UTME", "Mathematics", "Probability",
    "A bag contains 4 red and 6 blue balls. What is the probability of picking a red ball?",
    ["0.2", "0.3", "0.4", "0.6"], "C",
    "P(red) = 4/(4+6) = 4/10 = 0.4.",
    "Medium", 2022)
add("WAEC", "Mathematics", "Sets",
    "If P = {1,2,3,4} and Q = {3,4,5,6}, find P ∩ Q.",
    ["{1,2}", "{3,4}", "{5,6}", "{1,2,3,4,5,6}"], "B",
    "The intersection contains elements common to both sets: {3,4}.",
    "Easy", 2021)
add("NECO", "Mathematics", "Differentiation",
    "Differentiate y = 3x² + 2x with respect to x.",
    ["6x + 2", "3x + 2", "6x²", "6x"], "A",
    "dy/dx = 2×3x^(2-1) + 2×1 = 6x + 2.",
    "Hard", 2023)

# ---------------- English Language -----------------
add("UTME", "English Language", "Comprehension",
    "Choose the word that is nearest in meaning to 'ABUNDANT'.",
    ["Scarce", "Plentiful", "Empty", "Small"], "B",
    "'Abundant' means existing in large quantities, closest in meaning to 'plentiful'.",
    "Easy", 2022)
add("UTME", "English Language", "Antonyms",
    "Choose the word opposite in meaning to 'GENEROUS'.",
    ["Kind", "Stingy", "Wealthy", "Polite"], "B",
    "'Stingy' means unwilling to give or spend, the opposite of generous.",
    "Easy", 2021)
add("WAEC", "English Language", "Grammar",
    "Choose the option that best completes the sentence: 'Neither the teacher nor the students ___ ready.'",
    ["is", "are", "was", "be"], "B",
    "With 'neither...nor', the verb agrees with the noun closer to it — 'students' is plural, so 'are' is correct.",
    "Medium", 2022)
add("NECO", "English Language", "Grammar",
    "Fill the gap: She has been living here ___ 2015.",
    ["for", "since", "from", "at"], "B",
    "'Since' is used with a specific point in time; 'for' is used with a duration.",
    "Easy", 2021)
add("UTME", "English Language", "Idioms",
    "'To bite the bullet' means:",
    ["To eat quickly", "To face a difficult situation bravely", "To argue loudly", "To avoid responsibility"], "B",
    "The idiom 'bite the bullet' means to endure a painful or difficult situation with courage.",
    "Medium", 2023)
add("WAEC", "English Language", "Comprehension",
    "Choose the option nearest in meaning to 'METICULOUS'.",
    ["Careless", "Very careful and precise", "Fast", "Confused"], "B",
    "'Meticulous' describes someone who shows great attention to detail.",
    "Medium", 2022)
add("NECO", "English Language", "Grammar",
    "Choose the correctly punctuated sentence.",
    ["Its a lovely day isnt it", "It's a lovely day, isn't it?", "Its' a lovely day, isnt' it", "It is a lovely day isn't, it"], "B",
    "'It's' is the contraction of 'it is', and the sentence needs a comma before the tag question and a question mark at the end.",
    "Easy", 2020)
add("UTME", "English Language", "Synonyms",
    "Choose the word nearest in meaning to 'RELUCTANT'.",
    ["Eager", "Unwilling", "Certain", "Excited"], "B",
    "'Reluctant' means unwilling or hesitant to do something.",
    "Easy", 2023)

# ---------------- Biology -----------------
add("WAEC", "Biology", "Cell Biology",
    "Which organelle is known as the 'powerhouse of the cell'?",
    ["Nucleus", "Ribosome", "Mitochondrion", "Golgi body"], "C",
    "Mitochondria generate most of the cell's ATP through respiration, earning the nickname 'powerhouse of the cell'.",
    "Easy", 2022)
add("NECO", "Biology", "Genetics",
    "In humans, the sex of a child is determined by the chromosome contributed by the:",
    ["Mother only", "Father only", "Both parents equally", "Grandparents"], "B",
    "Males produce X or Y sperm; the father's contribution (X or Y) determines the child's sex.",
    "Medium", 2021)
add("UTME", "Biology", "Ecology",
    "The relationship between a tapeworm and its host is an example of:",
    ["Mutualism", "Commensalism", "Parasitism", "Predation"], "C",
    "A tapeworm benefits at the host's expense, which defines parasitism.",
    "Easy", 2023)
add("WAEC", "Biology", "Reproduction",
    "The male reproductive organ that produces sperm cells is the:",
    ["Prostate gland", "Testis", "Urethra", "Scrotum"], "B",
    "Sperm cells are produced in the testes through spermatogenesis.",
    "Easy", 2022)
add("NECO", "Biology", "Nutrition",
    "Deficiency of vitamin C in the diet leads to:",
    ["Rickets", "Scurvy", "Night blindness", "Beriberi"], "B",
    "Vitamin C deficiency causes scurvy, characterised by bleeding gums and poor wound healing.",
    "Medium", 2020)
add("UTME", "Biology", "Classification",
    "Which of these is a characteristic feature of arthropods?",
    ["Jointed legs and exoskeleton", "Backbone", "Feathers", "Mammary glands"], "A",
    "Arthropods are defined by a segmented body, jointed appendages, and a hard exoskeleton.",
    "Medium", 2022)

# ---------------- Chemistry -----------------
add("WAEC", "Chemistry", "Atomic Structure",
    "The number of protons in the nucleus of an atom is called its:",
    ["Mass number", "Atomic number", "Isotope number", "Valency"], "B",
    "The atomic number is defined as the number of protons in an atom's nucleus.",
    "Easy", 2022)
add("UTME", "Chemistry", "Periodic Table",
    "Elements in the same group of the periodic table have the same:",
    ["Atomic mass", "Number of neutrons", "Number of valence electrons", "Number of energy levels"], "C",
    "Elements in a group share the same number of valence electrons, giving them similar chemical properties.",
    "Medium", 2023)
add("NECO", "Chemistry", "Acids and Bases",
    "A substance with pH 3 is best described as:",
    ["Strongly basic", "Neutral", "Weakly basic", "Acidic"], "D",
    "A pH value below 7 indicates an acidic substance; pH 3 is fairly strongly acidic.",
    "Easy", 2021)
add("WAEC", "Chemistry", "Chemical Bonding",
    "The type of bond formed by the complete transfer of electrons is called:",
    ["Covalent bond", "Ionic bond", "Metallic bond", "Hydrogen bond"], "B",
    "An ionic bond forms when one atom transfers electrons completely to another, creating oppositely charged ions.",
    "Easy", 2022)
add("UTME", "Chemistry", "Stoichiometry",
    "How many moles of oxygen are needed to completely burn 1 mole of methane (CH₄ + 2O₂ → CO₂ + 2H₂O)?",
    ["1", "2", "3", "4"], "B",
    "The balanced equation shows 2 moles of O₂ are required per mole of methane.",
    "Hard", 2023)

# ---------------- Physics -----------------
add("UTME", "Physics", "Mechanics",
    "A body moving with uniform velocity has:",
    ["Increasing acceleration", "Zero acceleration", "Decreasing velocity", "Constant force acting on it"], "B",
    "Uniform velocity means the speed and direction do not change, so acceleration is zero.",
    "Easy", 2022)
add("WAEC", "Physics", "Electricity",
    "The SI unit of electrical resistance is the:",
    ["Ampere", "Volt", "Ohm", "Watt"], "C",
    "Electrical resistance is measured in ohms (Ω), named after Georg Ohm.",
    "Easy", 2021)
add("NECO", "Physics", "Waves",
    "The distance between two successive crests of a wave is called its:",
    ["Amplitude", "Frequency", "Wavelength", "Period"], "C",
    "Wavelength is defined as the distance between two consecutive corresponding points, e.g. two crests.",
    "Easy", 2020)
add("UTME", "Physics", "Energy",
    "A stone of mass 2kg is raised to a height of 5m. Calculate its potential energy. (g = 10m/s²)",
    ["10 J", "50 J", "100 J", "20 J"], "C",
    "PE = mgh = 2 × 10 × 5 = 100 J.",
    "Medium", 2023)
add("WAEC", "Physics", "Optics",
    "A ray of light passing from a less dense to a denser medium bends:",
    ["Away from the normal", "Towards the normal", "Parallel to the normal", "It does not bend"], "B",
    "When light enters a denser medium it slows down and bends towards the normal (refraction).",
    "Medium", 2022)

# ---------------- Economics -----------------
add("UTME", "Economics", "Basic Concepts",
    "Scarcity in economics refers to:",
    ["Limited resources relative to unlimited wants", "Poverty", "Lack of money", "Unemployment"], "A",
    "Scarcity is the fundamental economic problem of limited resources unable to satisfy unlimited human wants.",
    "Easy", 2022)
add("WAEC", "Economics", "Demand and Supply",
    "An increase in the price of a good, all things being equal, will lead to:",
    ["An increase in quantity demanded", "A decrease in quantity demanded", "No change in demand", "An increase in supply only"], "B",
    "By the law of demand, quantity demanded falls as price rises, ceteris paribus.",
    "Easy", 2021)
add("NECO", "Economics", "Market Structures",
    "A market with a single seller and no close substitutes is called:",
    ["Perfect competition", "Oligopoly", "Monopoly", "Duopoly"], "C",
    "A monopoly exists when a single firm is the sole supplier of a product with no close substitutes.",
    "Medium", 2020)
add("UTME", "Economics", "National Income",
    "Gross Domestic Product (GDP) measures:",
    ["Total income of citizens abroad", "Total value of goods and services produced within a country", "Government spending only", "Total exports"], "B",
    "GDP is the total monetary value of all goods and services produced within a country's borders in a period.",
    "Medium", 2023)

# ---------------- Government -----------------
add("WAEC", "Government", "Political Concepts",
    "The theory that political authority originates from the consent of the governed is called:",
    ["Divine right theory", "Social contract theory", "Force theory", "Marxist theory"], "B",
    "Social contract theory, associated with Hobbes, Locke, and Rousseau, holds that government derives legitimacy from the consent of the governed.",
    "Medium", 2022)
add("NECO", "Government", "Nigerian Constitution",
    "Nigeria practices which type of government system?",
    ["Unitary", "Federal", "Confederal", "Theocratic"], "B",
    "Nigeria operates a federal system with power shared between central and state governments.",
    "Easy", 2021)
add("UTME", "Government", "Arms of Government",
    "The arm of government responsible for making laws is the:",
    ["Executive", "Judiciary", "Legislature", "Civil service"], "C",
    "The legislature (parliament/National Assembly) is constitutionally responsible for law-making.",
    "Easy", 2022)

# ---------------- Literature-in-English -----------------
add("WAEC", "Literature-in-English", "Literary Devices",
    "A comparison of two unlike things using 'like' or 'as' is called:",
    ["Metaphor", "Simile", "Personification", "Irony"], "B",
    "A simile explicitly compares two different things using 'like' or 'as'.",
    "Easy", 2022)
add("NECO", "Literature-in-English", "Literary Devices",
    "Giving human qualities to non-human things is known as:",
    ["Simile", "Hyperbole", "Personification", "Alliteration"], "C",
    "Personification attributes human characteristics to non-human objects or ideas.",
    "Easy", 2021)

# ---------------- Accounting / Commerce -----------------
add("WAEC", "Accounting", "Basic Concepts",
    "The accounting equation is expressed as:",
    ["Assets = Liabilities - Capital", "Assets = Liabilities + Capital", "Capital = Assets + Liabilities", "Liabilities = Assets + Capital"], "B",
    "The fundamental accounting equation states Assets = Liabilities + Capital (Owner's Equity).",
    "Easy", 2022)
add("NECO", "Commerce", "Trade",
    "Buying and selling of goods within a country is known as:",
    ["Foreign trade", "Home trade", "Entrepot trade", "Balance of trade"], "B",
    "Home trade (or internal trade) refers to the exchange of goods and services within a country's borders.",
    "Easy", 2021)

# ---------------- Agricultural Science -----------------
add("WAEC", "Agricultural Science", "Soil Science",
    "The layer of soil richest in organic matter is the:",
    ["Subsoil", "Bedrock", "Topsoil", "Parent rock"], "C",
    "Topsoil contains the highest concentration of organic matter and nutrients, ideal for plant growth.",
    "Easy", 2022)

# ---------------- CRS -----------------
add("WAEC", "CRS", "Old Testament",
    "According to the Bible, who led the Israelites out of Egypt?",
    ["Abraham", "Moses", "David", "Joshua"], "B",
    "Moses led the Israelites out of slavery in Egypt, as recorded in the Book of Exodus.",
    "Easy", 2021)

# ---------------- History -----------------
add("WAEC", "History", "Pre-Colonial Nigeria",
    "The Sokoto Caliphate was founded by:",
    ["Usman dan Fodio", "Mungo Park", "Lord Lugard", "Oba Ewuare"], "A",
    "Usman dan Fodio led the Fulani jihad of 1804 that established the Sokoto Caliphate.",
    "Medium", 2020)

# ---------------- Yoruba / Igbo / Hausa (language basics) -----------------
add("WAEC", "Yoruba", "Vocabulary",
    "Ọ̀rọ̀ wo ni ìtumọ̀ rẹ̀ jẹ́ 'book' ní èdè Gẹ̀ẹ́sì?",
    ["Ilé", "Ìwé", "Omi", "Oúnjẹ"], "B",
    "'Ìwé' ni ọ̀rọ̀ Yorùbá fún 'book'.",
    "Easy", 2021)
add("WAEC", "Igbo", "Vocabulary",
    "Kedu ihe 'mmiri' pụtara na Bekee?",
    ["Fire", "Water", "House", "Food"], "B",
    "'Mmiri' means 'water' in Igbo.",
    "Easy", 2021)
add("WAEC", "Hausa", "Vocabulary",
    "Menene ma'anar kalmar 'ruwa' a Turanci?",
    ["House", "Water", "Fire", "Food"], "B",
    "'Ruwa' na nufin 'water' a Turanci.",
    "Easy", 2021)

# =====================================================================
# Algorithmically generated Mathematics questions (parameterised, verified)
# =====================================================================
_topics_cycle = ["Algebra", "Arithmetic", "Number Bases", "Ratio & Proportion"]

for i in range(40):
    a = random.randint(2, 9)
    b = random.randint(1, 20)
    x = random.randint(1, 15)
    result = a * x + b
    topic = _topics_cycle[i % len(_topics_cycle)]
    wrong = sorted({x - 1, x + 1, x + 2} - {x})
    options_vals = [x] + wrong[:3]
    while len(options_vals) < 4:
        options_vals.append(x + len(options_vals) + 1)
    random.shuffle(options_vals)
    correct_letter = "ABCD"[options_vals.index(x)]
    exam = ["UTME", "WAEC", "NECO"][i % 3]
    add(exam, "Mathematics", topic,
        f"If {a}x + {b} = {result}, find the value of x.",
        [str(v) for v in options_vals], correct_letter,
        f"Subtract {b} from both sides to get {a}x = {result - b}. "
        f"Divide both sides by {a} to get x = {x}.",
        "Easy" if i % 3 == 0 else "Medium",
        2019 + (i % 5))

for i in range(20):
    p = random.randint(2, 12)
    q = random.randint(2, 12)
    product = p * q
    wrong_vals = sorted({product + p, product - q, product + q} - {product})
    options_vals = [product] + wrong_vals[:3]
    while len(options_vals) < 4:
        options_vals.append(product + 10 + len(options_vals))
    random.shuffle(options_vals)
    correct_letter = "ABCD"[options_vals.index(product)]
    exam = ["UTME", "WAEC", "NECO"][i % 3]
    add(exam, "Mathematics", "Arithmetic",
        f"Evaluate: {p} × {q}",
        [str(v) for v in options_vals], correct_letter,
        f"{p} multiplied by {q} equals {product}.",
        "Easy", 2020 + (i % 4))

# =====================================================================
os.makedirs(os.path.dirname(__file__), exist_ok=True)
out_path = os.path.join(os.path.dirname(__file__), "questions.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(QUESTIONS, f, indent=2, ensure_ascii=False)

print(f"Generated {len(QUESTIONS)} questions -> {out_path}")
