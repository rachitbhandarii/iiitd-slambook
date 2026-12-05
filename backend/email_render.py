"""Compact, inline-styled rendering designed for email clients."""
import base64
import html

GROUPS = [
 ('01','First things first, you.','#ffe66b',[
  ('What is your full name?','full_name'),('What is your nickname?','nickname'),('When is your birthday?','birthday'),('Your Instagram handle?','instagram'),('Your email address?','email'),('Your college-life photo','@college')]),
 ('02','A few of your favourites.','#f59aba',[
  ('Fav song.','song'),('Fav movie.','movie'),('Fav snack.','snack'),('Describe yourself in three words.',('three_words_1','three_words_2','three_words_3')),('List three of your hobbies.',('hobbies_1','hobbies_2','hobbies_3')),('3 things that make you happy.',('happy_things_1','happy_things_2','happy_things_3')),("What is something about you that most people in this circle probably do not know?",'unknown_fact')]),
 ('03','Once upon a college.','#a8e5cf',[
  ('If you could relive one particular day from college, which would it be?','relive_day'),('What is your favourite place on campus, and why?','campus_place'),('Your college life as a song?','college_song'),('Your college life as a movie?','college_movie')]),
 ('04','Then, now & what is next.','#cbb8f6',[
  ('If you could go back and meet your first-year self, what would you tell them?','first_year_self'),('Where do you see yourself in the next 5 years?','five_years')]),
 ('05','Who is most likely to...','#ffbf72',[
  ('Become ridiculously successful?','successful'),('Disappear and return after six months like nothing happened?','disappear'),('Get married first?','married'),('Still be partying at 50 (or equivalent chaos)?','partying'),('Become a politician?','politician'),("Become everyone's therapist?",'therapist'),('Organise the next reunion?','reunion')]),
 ('06','A little about us.','#98d9f4',[
  ("What place do I hold in your life, and how would you describe the role I've played in it?",'role'),("What's a memory involving me that you'll never forget?",'memory'),('If you could preserve one photograph of us from these years, which would it be?','@shared')])]

def render_response_email(values, college, college_type, shared, shared_type, signature, include_photos=True):
    def esc(value):
        return html.escape(str(value), quote=True).replace('\n','<br>')
    def image(data,mime):
        return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
    ornaments = {
        '01': ('&#127891;', 'BATCH OF 2027', '+1'),
        '02': ('&#127836;', 'NESCAFE RUNS', 'LITTLE JOYS'),
        '03': ('&#127790;', 'CALI-B TUESDAYS', 'CORE MEMORIES'),
        '04': ('&#128221;', 'THEN & NOW', 'TO BE CONTINUED'),
        '05': ('&#127942;', 'THE AWARDS', 'NAME NAMES'),
        '06': ('&#128155;', 'YOU & ME', 'KEEP FOREVER'),
    }
    photo_frame = ('display:block;width:100%;max-width:430px;height:auto;'
                   'border:9px solid #fffaf0;border-bottom-width:24px;box-sizing:border-box;')
    blocks=[]
    for number,title,color,fields in GROUPS:
        icon, sticker_a, sticker_b = ornaments[number]
        rows=[]
        for label,key in fields:
            if key=='@college':
                answer=(f'<img src="{image(college,college_type)}" alt="College-life photo" width="430" style="{photo_frame}">' if include_photos and college else ('<span>Not provided.</span>' if not college else '<span style="color:#ffe66b">Photo omitted from this email; the original remains saved with the response.</span>'))
            elif key=='@shared':
                answer=(f'<img src="{image(shared,shared_type)}" alt="Our photograph" width="430" style="{photo_frame}">' if include_photos and shared else ('<span>Not provided.</span>' if not shared else '<span style="color:#ffe66b">Photo omitted from this email; the original remains saved with the response.</span>'))
            elif isinstance(key,tuple):
                answer=''.join(f'<span style="display:inline-block;background:#39324b;color:#fff7e5;padding:7px 11px;margin:2px 5px 4px 0;border-radius:4px;font-family:Georgia,serif;font-size:16px;">{i}. {esc(values[k])}</span>' for i,k in enumerate(key,1))
            else:
                answer=esc(values[key])
            rows.append(f'<tr><td style="padding:0 0 20px 0;"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0"><tr><td width="4" style="background:{color};font-size:1px;line-height:1px;">&nbsp;</td><td style="padding:2px 0 2px 13px;"><div style="font-family:Arial,sans-serif;font-size:12px;line-height:1.5;font-weight:bold;color:#bab4ce;padding-bottom:7px;">{esc(label)}</div><div style="font-family:Georgia,serif;font-size:17px;line-height:1.5;color:#fffaf0;word-break:break-word;">{answer}</div></td></tr></table></td></tr>')
        body=''.join(rows)
        blocks.append(f'<tr><td style="padding:34px 24px 12px;background:#211e32;border-bottom:1px solid #50455f;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td><div style="font-family:Arial,sans-serif;font-size:10px;letter-spacing:2px;font-weight:bold;color:{color};">CHAPTER {number} &nbsp; / &nbsp; THE SLAM BOOK</div><h2 style="font-family:Georgia,serif;font-weight:normal;font-size:29px;line-height:1.12;color:#fffaf0;margin:12px 0 15px;">{esc(title)}</h2></td><td width="58" align="right" valign="top"><div style="background:{color};color:#211e32;width:44px;height:44px;line-height:44px;text-align:center;border-radius:8px;font-size:24px;">{icon}</div></td></tr></table><div style="margin:0 0 26px;"><span style="display:inline-block;background:{color};color:#211e32;font:700 9px Arial,sans-serif;letter-spacing:1px;padding:7px 9px;margin:0 5px 5px 0;">{sticker_a}</span><span style="display:inline-block;border:1px solid {color};color:{color};font:700 9px Arial,sans-serif;letter-spacing:1px;padding:6px 9px;margin:0 0 5px 0;">{sticker_b}</span></div><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{body}</table></td></tr>')
    signature_url = image(signature, 'image/png') if signature else ''
    signature_html = (f'<img src="{signature_url}" alt="T-shirt signature" width="430" style="display:block;width:100%;max-width:430px;height:auto;background:#fffaf0;border:9px solid #fff;border-bottom-width:24px;box-sizing:border-box;">' if signature else '<p>Not provided.</p>')
    sections=''.join(blocks)
    name=esc(values['full_name'])
    result=f"""<!doctype html><html><head><meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light"></head><body style="margin:0;padding:0;background:#11111e;color:#fffaf0;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#11111e;"><tr><td align="center" style="padding:20px 12px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:640px;background:#211e32;">

<tr><td style="background:#151421;padding:38px 24px 32px;border-bottom:5px solid #f37ca7;"><div style="font-family:Arial,sans-serif;font-size:10px;font-weight:bold;letter-spacing:2px;color:#ffe66b;">&#127891; &nbsp; chandigarhdalaunda's Slam Book</div><h1 style="font-family:Georgia,serif;color:#fffaf0;font-weight:normal;font-size:42px;line-height:1.08;margin:24px 0 15px;">these are<br>the days<span style="color:#f78bb8;">.</span><br><em style="color:#f78bb8;">remember?</em></h1><p style="font-family:Arial,sans-serif;font-size:15px;line-height:1.6;color:#d8cee0;margin:0 0 20px;">a little piece of college, filled in by <strong style="color:#fff;">{name}</strong></p><span style="display:inline-block;background:#ffe66b;color:#25213c;font:700 10px Arial,sans-serif;letter-spacing:1px;padding:9px 12px;">MADE FOR THE MEMORIES &nbsp; &#9825;</span></td></tr>
{sections}
<tr><td style="padding:32px 24px;background:#a8e5cf;"><div style="font-family:Arial,sans-serif;font-size:10px;font-weight:bold;letter-spacing:2px;color:#21453d;">ONE LAST SCRIBBLE &nbsp; &#10022;</div><h2 style="font-family:Georgia,serif;font-size:30px;font-weight:normal;color:#25213c;margin:12px 0 20px;">signed with <em>love.</em></h2>{signature_html}</td></tr>
<tr><td style="padding:32px 24px;background:#f582ae;color:#25213c;"><div style="font:700 10px Arial,sans-serif;letter-spacing:2px;margin-bottom:14px;">THAT'S A WRAP, FRIEND</div><div style="font-family:Georgia,serif;font-size:28px;line-height:1.2;">acha chalta hun,<br><em>duaon mei yaad rakhna!</em></div><p style="font:14px/1.5 Arial,sans-serif;margin:16px 0 0;">thank you for being part of the story. &#9825;</p></td></tr>
</table></td></tr></table></body></html>"""
    return result.encode('utf-8')
