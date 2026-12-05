"""Fixed SMS templates in English and Odia. No language model is used.

ODIA STATUS: the Odia text below was drafted without a native speaker. It
MUST be checked by a native Odia reader before any demo claim beyond
"draft". The app shows a banner saying so.
"""
import re

ODIA_CHECKED = False   # flip to True only after a native speaker signs off
# 5 Dec 2026: hold_intro, held_after_ask, hold_rights and complaint_ack were
# rewritten / added in both languages. The new Odia lines are also an UNCHECKED draft.

T = {
    "en": {
        "header": "Bank notice, a/c {masked}. Case {case_id}.",
        "ask_intro": "On {date} we saw {n} payments in {span} minutes. Your money is NOT blocked.",
        "ask_menu": "Press 1 to answer one question. Press 2 to hear why we are asking.",
        "hold_intro": "Rs {hold_amount} of your money is on hold while an officer checks it, until {expires} at most. The rest of your money is free to use.",
        "hold_rights": "You have {reply_days} days to reply or give papers. If the hold is wrong, the officer removes it. Officer: {officer_name}, call {officer_phone}.",
        "complaint_ack": "Your complaint on case {case_id} is received. It will be resolved within {complaint_days} days.",
        "hold_menu": "Press 1 if this is wrong. Press 2 to hear all the reasons.",
        "reason_intro": "Why:",
        "ack": "Thank you. An officer will check your answer. Your answer alone does not change your account.",
        "released": "The hold on Rs {hold_amount} is removed. All your money is free to use.",
        "closed": "We checked. No action on your account. Thank you.",
        "extended": "The hold on Rs {hold_amount} is extended until {expires}. An officer will call you. Press 1 if this is wrong.",
        "escalated": "Your case is with a senior officer. Rs {hold_amount} stays on hold until {expires}.",
        "expired": "The hold on Rs {hold_amount} has ended. All your money is free to use.",
        "held_after_ask": "Rs {hold_amount} of your money is now on hold while an officer checks it, until {expires} at most. The rest is free to use.",
        "R1": "{n} payments came from different people within {span} minutes.",
        "R2": "Most of this money was sent out soon after it arrived.",
        "R3": "The account is new (opened {age} days ago).",
        "R4": "Most senders had never paid this account before.",
        "R5": "This is much more money than the account usually gets in a day.",
        "R6": "Payments came at night, between 12 and 5 am.",
        "Q_SOURCE": "Where did this money come from?",
        "Q_KNOW": "Do you know the people who sent this money?",
        "Q_ASKED": "Did anyone ask you to receive or pass on money for them?",
        "Q_ONWARD": "Did you yourself send this money on to someone?",
        "A_Q_SOURCE": ["Wages or work", "Family", "Savings group (SHG)", "Shop sales", "Not sure"],
        "A_Q_KNOW": ["Yes, all of them", "Some of them", "No"],
        "A_Q_ASKED": ["Yes", "No"],
        "A_Q_ONWARD": ["Yes, I did", "No", "Someone else used my phone"],
        "press": "Press",
    },
    "or": {
        "header": "ବ୍ୟାଙ୍କ ସୂଚନା, ଖାତା {masked}। କେସ୍ {case_id}।",
        "ask_intro": "{date} ରେ {span} ମିନିଟ ମଧ୍ୟରେ {n}ଟି ଟଙ୍କା ଜମା ହୋଇଛି। ଆପଣଙ୍କ ଟଙ୍କା ଅଟକା ଯାଇନାହିଁ।",
        "ask_menu": "ଗୋଟିଏ ପ୍ରଶ୍ନର ଉତ୍ତର ଦେବାକୁ 1 ଦବାନ୍ତୁ। କାହିଁକି ପଚାରୁଛୁ ଶୁଣିବାକୁ 2 ଦବାନ୍ତୁ।",
        "hold_intro": "ଜଣେ ଅଧିକାରୀ ଯାଞ୍ଚ କରୁଥିବା ବେଳେ ଆପଣଙ୍କ ଟଙ୍କା {hold_amount} ସର୍ବାଧିକ {expires} ପର୍ଯ୍ୟନ୍ତ ଅଟକା ରହିବ। ବାକି ଟଙ୍କା ଆପଣ ବ୍ୟବହାର କରିପାରିବେ।",
        "hold_rights": "ଉତ୍ତର ଦେବା ବା କାଗଜପତ୍ର ଦେବା ପାଇଁ ଆପଣଙ୍କ ପାଖରେ {reply_days} ଦିନ ଅଛି। ଅଟକ ଭୁଲ ହେଲେ ଅଧିକାରୀ ଏହାକୁ ହଟାଇବେ। ଅଧିକାରୀ: {officer_name}, ଫୋନ {officer_phone}।",
        "complaint_ack": "କେସ୍ {case_id} ଉପରେ ଆପଣଙ୍କ ଅଭିଯୋଗ ମିଳିଛି। {complaint_days} ଦିନ ମଧ୍ୟରେ ଏହାର ସମାଧାନ ହେବ।",
        "hold_menu": "ଏହା ଭୁଲ ହେଲେ 1 ଦବାନ୍ତୁ। ସବୁ କାରଣ ଶୁଣିବାକୁ 2 ଦବାନ୍ତୁ।",
        "reason_intro": "କାରଣ:",
        "ack": "ଧନ୍ୟବାଦ। ଜଣେ ଅଧିକାରୀ ଆପଣଙ୍କ ଉତ୍ତର ଯାଞ୍ଚ କରିବେ। କେବଳ ଆପଣଙ୍କ ଉତ୍ତରରେ ଖାତାରେ କିଛି ବଦଳିବ ନାହିଁ।",
        "released": "ଟଙ୍କା {hold_amount} ଉପରୁ ଅଟକ ହଟାଯାଇଛି। ଆପଣଙ୍କ ସମସ୍ତ ଟଙ୍କା ବ୍ୟବହାର କରିପାରିବେ।",
        "closed": "ଆମେ ଯାଞ୍ଚ କଲୁ। ଆପଣଙ୍କ ଖାତାରେ କୌଣସି କାର୍ଯ୍ୟାନୁଷ୍ଠାନ ନିଆଯାଇନାହିଁ। ଧନ୍ୟବାଦ।",
        "extended": "ଟଙ୍କା {hold_amount} ଉପରେ ଅଟକ {expires} ପର୍ଯ୍ୟନ୍ତ ବଢ଼ାଯାଇଛି। ଜଣେ ଅଧିକାରୀ ଆପଣଙ୍କୁ ଫୋନ କରିବେ। ଏହା ଭୁଲ ହେଲେ 1 ଦବାନ୍ତୁ।",
        "escalated": "ଆପଣଙ୍କ କେସ୍ ଜଣେ ବରିଷ୍ଠ ଅଧିକାରୀଙ୍କ ପାଖରେ ଅଛି। ଟଙ୍କା {hold_amount} {expires} ପର୍ଯ୍ୟନ୍ତ ଅଟକା ରହିବ।",
        "expired": "ଟଙ୍କା {hold_amount} ଉପରେ ଅଟକର ସମୟ ସରିଗଲା। ଆପଣଙ୍କ ସମସ୍ତ ଟଙ୍କା ବ୍ୟବହାର କରିପାରିବେ।",
        "held_after_ask": "ଜଣେ ଅଧିକାରୀ ଯାଞ୍ଚ କରୁଥିବା ବେଳେ ଆପଣଙ୍କ ଟଙ୍କା {hold_amount} ବର୍ତ୍ତମାନ ସର୍ବାଧିକ {expires} ପର୍ଯ୍ୟନ୍ତ ଅଟକା ରହିବ। ବାକି ଟଙ୍କା ବ୍ୟବହାର କରିପାରିବେ।",
        "R1": "{span} ମିନିଟ ମଧ୍ୟରେ ଅଲଗା ଅଲଗା ଲୋକଙ୍କଠାରୁ {n}ଟି ଟଙ୍କା ଆସିଲା।",
        "R2": "ଏହି ଟଙ୍କାର ଅଧିକାଂଶ ଆସିବା ପରେ ଶୀଘ୍ର ବାହାରକୁ ପଠାଯାଇଛି।",
        "R3": "ଖାତାଟି ନୂଆ ({age} ଦିନ ପୂର୍ବରୁ ଖୋଲାଯାଇଛି)।",
        "R4": "ଅଧିକାଂଶ ପଠାଉଥିବା ଲୋକ ଏହି ଖାତାକୁ ପୂର୍ବରୁ କେବେ ଟଙ୍କା ପଠାଇନଥିଲେ।",
        "R5": "ଏହି ଖାତାରେ ସାଧାରଣତଃ ଦିନକରେ ଯେତିକି ଟଙ୍କା ଆସେ, ଏହା ତାଠାରୁ ବହୁତ ଅଧିକ।",
        "R6": "ରାତି 12ଟାରୁ 5ଟା ମଧ୍ୟରେ ଟଙ୍କା ଆସିଲା।",
        "Q_SOURCE": "ଏହି ଟଙ୍କା କେଉଁଠାରୁ ଆସିଲା?",
        "Q_KNOW": "ଯେଉଁମାନେ ଟଙ୍କା ପଠାଇଲେ, ଆପଣ ସେମାନଙ୍କୁ ଜାଣନ୍ତି କି?",
        "Q_ASKED": "କେହି ଆପଣଙ୍କୁ ତାଙ୍କ ପାଇଁ ଟଙ୍କା ନେବାକୁ ବା ଆଗକୁ ପଠାଇବାକୁ କହିଥିଲେ କି?",
        "Q_ONWARD": "ଏହି ଟଙ୍କା ଆପଣ ନିଜେ ଆଗକୁ ପଠାଇଲେ କି?",
        "A_Q_SOURCE": ["ମଜୁରି ବା କାମ", "ପରିବାର", "ସ୍ୱୟଂ ସହାୟକ ଗୋଷ୍ଠୀ (SHG)", "ଦୋକାନ ବିକ୍ରି", "ଜାଣିନାହିଁ"],
        "A_Q_KNOW": ["ହଁ, ସମସ୍ତଙ୍କୁ", "କିଛି ଲୋକଙ୍କୁ", "ନାହିଁ"],
        "A_Q_ASKED": ["ହଁ", "ନାହିଁ"],
        "A_Q_ONWARD": ["ହଁ, ମୁଁ ପଠାଇଲି", "ନାହିଁ", "ଅନ୍ୟ କେହି ମୋ ଫୋନ ବ୍ୟବହାର କଲେ"],
        "press": "ଦବାନ୍ତୁ",
    },
}


def render(key, lang, **fields):
    return T[lang][key].format(**fields)


def question_menu(qid, lang):
    lines = [T[lang][qid]]
    for i, a in enumerate(T[lang]["A_" + qid], start=1):
        lines.append(f"{i} - {a}")
    return "\n".join(lines)


def validate(message, case_fields):
    """Block any number in a message that is not in the case record.
    A cheap guard against a template (or, later, a model) stating a fact the
    case does not support. Returns (ok, list_of_unsupported_numbers)."""
    allowed = set()
    for v in case_fields.values():
        allowed.update(re.findall(r"\d+", str(v)))
    allowed.update({"0", "1", "2", "3", "4", "5", "12"})   # keypad keys and '12 to 5 am'
    found = re.findall(r"\d+", message)
    bad = [x for x in found if x not in allowed]
    return (not bad, bad)
