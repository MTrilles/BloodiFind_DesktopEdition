import threading
from flask import Flask, request, render_template_string
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
import logging
import time
import random
import re

# Disable Flask console logging so it doesn't spam your Tkinter terminal
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR) 

import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
import bcrypt
from db_helper import get_db_connection
from tkinter import simpledialog
from PIL import Image, ImageTk, ImageDraw, ImageGrab, ImageFilter
from tkintermapview import TkinterMapView
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import os   


SECURITY_PASSWORD_SALT = 'bloodifind-email-confirm'
serializer = URLSafeTimedSerializer('your_super_secret_key_123!')

BASE_PATH = os.path.dirname(os.path.abspath(__file__))
LOGO_FILE = os.path.join(BASE_PATH, "Pictures\LDH Logo.jpg")
BG_IMAGE_PATH = os.path.join(BASE_PATH, "Pictures\bg-dashboard.png")

# ==========================================
# SPLASH SCREEN COMPONENT
# ==========================================

ctk.set_appearance_mode("light")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")

LOGIN_ALERT_HTML = """
<!DOCTYPE html>
<html>
<body style="font-family: Arial, sans-serif; background-color: #f4f4f9; padding: 20px;">
    <div style="background-color: #ffffff; padding: 30px; border-radius: 10px; max-width: 500px; margin: 0 auto; border-top: 5px solid #8B0000;">
        <h2 style="color: #b91c1c;">New Login Detected</h2>
        <p>Hello {{ first_name }},</p>
        <p>You are currently logged in on a device.</p>
        <p>If this was you, you can safely ignore this email.</p>
        <p><strong>If you are not the one using it</strong>, please report it to the admin immediately by clicking the button below so we can secure your account.</p>
        <div style="text-align: center; margin: 30px 0;">
            <a href="{{ report_url }}" style="background-color: #e10000; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; font-weight: bold;">Report Now</a>
        </div>
        <p style="color: #666666; font-size: 12px;">Stay safe,<br>The Bloodifind Team</p>
    </div>
</body>
</html>
"""

def send_login_alert_email_async(recipient_email, first_name, user_id):
    try:
        # We reuse your existing serializer to generate a secure, timed token
        token = serializer.dumps(user_id, salt='login-alert-salt')
        report_url = f"http://127.0.0.1:5000/report_unrecognized?token={token}"
        
        html_content = LOGIN_ALERT_HTML.replace("{{ first_name }}", first_name).replace("{{ report_url }}", report_url)
        
        sender_email = "bloodifind.app@gmail.com"
        sender_password = "gvvh euyc gppp irii"
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = "Security Alert: New Login to Bloodifind"
        msg['From'] = f"Bloodifind <{sender_email}>"
        msg['To'] = recipient_email
        msg.attach(MIMEText(html_content, 'html'))
        
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, msg.as_string())
            
    except Exception as e:
        print(f"Failed to send login alert email: {e}")

def send_verification_email(recipient_email, first_name, confirm_url):
    sender_email = "bloodifind.app@gmail.com"
    sender_password = "gvvh euyc gppp irii"
    
    # Setup SMTP server connection (Gmail)
    smtp_server = "smtp.gmail.com"
    port = 465  # For SSL
    
    # Create message container
    msg = MIMEMultipart('alternative')
    msg['Subject'] = "Verify your email address - Bloodifind"
    msg['From'] = f"Bloodifind <{sender_email}>"
    msg['To'] = recipient_email

    # Path to your email template
    template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Email Templates\email_verification.html")
    
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        
        # Simple placeholder replacement (matching the {{ placeholder }} format in your HTML)
        html_content = html_content.replace("{{ first_name }}", first_name)
        html_content = html_content.replace("{{ confirm_url }}", confirm_url)
        
        # Attach HTML body
        part2 = MIMEText(html_content, 'html')
        msg.attach(part2)
        
        # Connect and send
        with smtplib.SMTP_SSL(smtp_server, port) as server:
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, msg.as_string())
        print(f"Verification email successfully sent to {recipient_email}")
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False

def generate_password_hash(password: str) -> str:
    """Generates a bcrypt hash and formats it with the $2y$ prefix."""
    # rounds=10 ensures the output contains '$10$' as requested in your template
    salt = bcrypt.gensalt(rounds=10) 
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    
    # Python's bcrypt uses $2b$, so we swap it to $2y$ for your specific template
    return hashed.decode('utf-8').replace('$2b$', '$2y$')

def check_password_hash(pwhash: str, password: str) -> bool:
    """Verifies a password against a $2y$ bcrypt hash."""
    # Swap the $2y$ back to $2b$ so Python's bcrypt module can process it
    standard_hash = pwhash.replace('$2y$', '$2b$').encode('utf-8')
    return bcrypt.checkpw(password.encode('utf-8'), standard_hash)

class SplashScreen:
    def __init__(self, root):
        self.root = root
        self.root.title("Loading BloodiFind...")
        
        # Window size and positioning
        width, height = 500, 350
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - (width // 2)
        y = (screen_height // 2) - (height // 2)
        
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.overrideredirect(True)
        self.root.configure(bg="#ffffff")

        # --- SET TASKBAR ICON ---
        try:
            if os.path.exists(LOGO_FILE):
                icon_img = Image.open(LOGO_FILE)
                self.splash_icon = ImageTk.PhotoImage(icon_img)
                self.root.wm_iconphoto(True, self.splash_icon)
        except Exception as e:
            print(f"Splash icon error: {e}")

        # --- MAIN CANVAS ---
        self.canvas = tk.Canvas(self.root, width=width, height=height, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # --- BACKGROUND IMAGE (LOWERED OPACITY) ---
        bg_path = os.path.join(BASE_PATH, "Pictures", "hands.png")
        if not os.path.exists(bg_path):
            bg_path = os.path.join(BASE_PATH, "Pictures", "hands.jpg")

        try:
            if os.path.exists(bg_path):
                # 1. Load and resize the image
                img = Image.open(bg_path).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
                
                # 2. Create a solid white background of the same size
                white_bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
                
                # 3. Blend them together (alpha=0.35 means the hands image is at 35% opacity)
                # Change 0.35 to a lower number (like 0.2) to make it lighter, or higher (0.6) for darker
                img = Image.blend(white_bg, img, alpha=0.75)
                
                self.bg_img = ImageTk.PhotoImage(img)
                self.canvas.create_image(0, 0, image=self.bg_img, anchor="nw")
            else:
                self.canvas.configure(bg="#ffffff")
        except Exception as e:
            print(f"Splash background error: {e}")
            self.canvas.configure(bg="#ffffff")

        # Border to frame the splash screen
        self.canvas.create_rectangle(1, 1, width-1, height-1, outline="#cccccc", width=2)

        # --- LOGO (CIRCULAR MASK TO REMOVE JPG BOUNDING BOX) ---
        try:
            if os.path.exists(LOGO_FILE):
                raw_img = Image.open(LOGO_FILE).convert("RGBA")
                target_size = 110
                scale = 4
                big_size = target_size * scale
                
                raw_img = raw_img.resize((big_size, big_size), Image.Resampling.LANCZOS)
                
                mask = Image.new("L", (big_size, big_size), 0)
                draw = ImageDraw.Draw(mask)
                draw.ellipse((0, 0, big_size - 1, big_size - 1), fill=255)
                
                raw_img.putalpha(mask)
                
                final_img = raw_img.resize((target_size, target_size), Image.Resampling.LANCZOS)
                self.logo_photo = ImageTk.PhotoImage(final_img)
                
                self.canvas.create_image(width//2, 90, image=self.logo_photo, anchor="center")
        except Exception as e:
            print(f"Splash logo error: {e}")   

        # --- TEXT ELEMENTS ---
        self.canvas.create_text(width//2, 175, text="BloodiFind", font=("Helvetica", 28, "bold"), fill="#b91c1c", anchor="center")
        self.canvas.create_text(width//2, 210, text="Saving Lives, One Drop at a Time", font=("Helvetica", 10, "italic"), fill="#000000", anchor="center")
        
        self.status_text_id = self.canvas.create_text(width//2, 250, text="Initializing...", font=("Helvetica", 9), fill="#000000", anchor="center")

        # --- CUSTOM CANVAS PROGRESS BAR ---
        self.bar_x1 = 50
        self.bar_y1 = 275
        self.bar_x2 = 450
        self.bar_y2 = 283
        self.bar_width = self.bar_x2 - self.bar_x1

        # Background track for the progress bar
        self.round_rectangle(self.canvas, self.bar_x1, self.bar_y1, self.bar_x2, self.bar_y2, radius=4, fill="#ffffff", outline="#ffffff")
        
        # The filling part of the progress bar (starts at 0 width)
        self.progress_id = self.round_rectangle(self.canvas, self.bar_x1, self.bar_y1, self.bar_x1, self.bar_y2, radius=4, fill="#b91c1c", outline="")

        # Animation variables
        self.target_percent = 0
        self.current_percent = 0
        
        # Start loops
        self.smooth_update() 
        self.logic_loop()

    def round_rectangle(self, canvas, x1, y1, x2, y2, radius=25, **kwargs):
        """Draws a smooth rounded rectangle on the canvas."""
        if x2 - x1 < radius * 2:
            return canvas.create_rectangle(x1, y1, x2, y2, **kwargs)

        points = [
            x1+radius, y1, x1+radius, y1, x2-radius, y1, x2-radius, y1, 
            x2, y1, x2, y1+radius, x2, y1+radius, x2, y2-radius, 
            x2, y2-radius, x2, y2, x2-radius, y2, x2-radius, y2, 
            x1+radius, y2, x1+radius, y2, x1, y2, x1, y2-radius, 
            x1, y2-radius, x1, y1+radius, x1, y1+radius, x1, y1
        ]
        return canvas.create_polygon(points, **kwargs, smooth=True)

    def smooth_update(self):
        """High-frequency loop for fluid motion of the custom progress bar."""
        if self.current_percent < self.target_percent:
            self.current_percent += 0.3 
            if self.current_percent > 100: 
                self.current_percent = 100
                
            new_x2 = self.bar_x1 + (self.bar_width * (self.current_percent / 100.0))
            
            self.canvas.delete(self.progress_id)
            self.progress_id = self.round_rectangle(self.canvas, self.bar_x1, self.bar_y1, new_x2, self.bar_y2, radius=4, fill="#b91c1c", outline="")
        
        self.update_loop_id = self.root.after(15, self.smooth_update)

    def logic_loop(self):
        """Simulates loading milestones."""
        steps = [
            (25, "Connecting to database..."),
            (55, "Loading user interface..."),
            (85, "Synchronizing records..."),
            (100, "Welcome to BloodiFind!")
        ]

        def process_step(index=0):
            if index < len(steps):
                self.target_percent, status = steps[index]
                self.canvas.itemconfig(self.status_text_id, text=status)
                self.root.after(1000, lambda: process_step(index + 1))
            else:
                self.root.after(800, self.finish_loading)

        process_step()

    def finish_loading(self):
        self.root.after_cancel(self.update_loop_id)
        self.root.destroy()
# ==========================================
# MAIN APP CLASS
# ==========================================

class BloodifindApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bloodifind: Desktop Edition")
        self.geometry("1000x700")
        self.minsize(800, 600)
        self.state('zoomed') 

        # --- CORRECTED WINDOW ICON LOGIC ---
        try:
            if os.path.exists(LOGO_FILE):
                # Use PIL to handle JPG
                icon_img = Image.open(LOGO_FILE)
                # Keep a reference so garbage collector doesn't delete it
                self.app_icon = ImageTk.PhotoImage(icon_img)  
                # Set icon for the window (True makes it apply to all sub-windows)
                self.wm_iconphoto(True, self.app_icon)
            else:
                print(f"Warning: Icon file not found at {LOGO_FILE}")
        except Exception as e:
            print(f"Could not load window icon: {e}")

        self.configure(bg="#f4f4f9")
        
        # ... (Remaining initialization code for frames remains the same)
        self.current_user_id = None
        self.current_user_name = None
        self.is_admin = 0 
        self.container = tk.Frame(self, bg="#f4f4f9")
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        # Assuming the Frame classes (LoginFrame, etc.) are defined below this
        self.frames = {}
        # Make sure both TermsOfServiceFrame and PrivacyPolicyFrame are in this list!
        for F in (LoginFrame, RegisterFrame, DashboardFrame, ProfileFrame, DashboardMapFrame, 
                  ChatRequestsFrame, ForgotPasswordFrame, TermsOfServiceFrame, PrivacyPolicyFrame):  # <--- ADDED HERE
            page_name = F.__name__
            frame = F(parent=self.container, controller=self)
            self.frames[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.show_frame("LoginFrame")

    def show_frame(self, page_name):
        frame = self.frames[page_name]
        frame.tkraise()
        
        # Refresh data when frames are opened
        if page_name == "DashboardFrame":
            frame.load_donors()
        elif page_name == "ProfileFrame":
            frame.load_profile()
        elif page_name == "DashboardMapFrame":
            frame.refresh_map()
            frame.reset_sidebar() # <--- NEW LINE: Resets the canvas directly
            
        elif page_name == "ChatRequestsFrame":
            frame.load_requests()

# ==========================================
# AUTHENTICATION FRAMES
# ==========================================

# ==========================================
# CUSTOM UI COMPONENTS (ROUNDED BORDERS & FADES)
# ==========================================

# ==========================================
# CUSTOM UI COMPONENTS (ROUNDED BORDERS & FADES)
# ==========================================



class RoundedFadeEntry(tk.Canvas):
    def __init__(self, parent, width=300, height=40, radius=15, bg_color="#ffffff", inactive_border="#cccccc", active_border="#7ac3ff", show="", **kwargs):
        super().__init__(parent, width=width, height=height, bg=bg_color, highlightthickness=0)
        self.radius = radius
        self.inactive_border = inactive_border
        self.active_border = active_border 
        self.bg_color = bg_color
        self.entry_width = width
        self.entry_height = height

        # Pre-generate perfect smooth images for normal and active states
        self.img_inactive = self.create_rounded_image(self.inactive_border)
        self.img_active = self.create_rounded_image(self.active_border)

        self.rect_id = self.create_image(width//2, height//2, image=self.img_inactive)

        self.entry = tk.Entry(self, bd=0, highlightthickness=0, bg=self.bg_color, show=show, font=("Helvetica", 10), **kwargs)
        self.create_window(radius + 5, height//2, window=self.entry, anchor="w", width=width - (radius*2) - 10)

        self.entry.bind("<FocusIn>", self.on_focus_in)
        self.entry.bind("<FocusOut>", self.on_focus_out)

    def create_rounded_image(self, border_color):
        """Uses PIL to draw a perfect anti-aliased border."""
        scale = 4
        w, h = self.entry_width * scale, self.entry_height * scale
        r = self.radius * scale
        
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, w-1, h-1), radius=r, fill=self.bg_color, outline=border_color, width=1*scale)
        
        img = img.resize((self.entry_width, self.entry_height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def on_focus_in(self, event): 
        self.itemconfig(self.rect_id, image=self.img_active)

    def on_focus_out(self, event): 
        self.itemconfig(self.rect_id, image=self.img_inactive)
        
    def get(self): return self.entry.get()
    def delete(self, first, last=None): self.entry.delete(first, last)
    def insert(self, index, string): self.entry.insert(index, string)
    def config(self, **kwargs): self.entry.config(**kwargs)
    def cget(self, key): return self.entry.cget(key)


class RoundedCard(tk.Canvas):
    def __init__(self, parent, width, height, radius=20, bg_color="#ffffff", border_color="#E8E8E8", active_border="#ffffff"):
        # We set the canvas bg to match the dark tint of your slideshow (#1e293b)
        # This makes the 4 square corners blend perfectly into the background.
        super().__init__(parent, width=width, height=height, bg="#FFFFFF", highlightthickness=0) 
        
        self.radius = radius
        self.bg_color = bg_color
        self.border_color = border_color
        self.active_border = active_border
        self.card_width = width
        self.card_height = height

        self.img_inactive = self.create_rounded_image(self.border_color)
        self.img_active = self.create_rounded_image(self.active_border)

        # This draws the actual rounded shape
        self.rect_id = self.create_image(width//2, height//2, image=self.img_inactive)

        self.interior = tk.Frame(self, bg=self.bg_color)
        # Centering the interior frame inside the rounded image
        self.create_window(width//2, height//2, window=self.interior, anchor="center", width=width-50, height=height-50)

    def create_rounded_image(self, border_color):
        scale = 4
        w, h = self.card_width * scale, self.card_height * scale
        r = self.radius * scale
        
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, w-1, h-1), radius=r, fill=self.bg_color, outline=border_color, width=1*scale)
        
        img = img.resize((self.card_width, self.card_height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def highlight(self, event=None):
        self.itemconfig(self.rect_id, image=self.img_active)

    def unhighlight(self, event=None):
        self.itemconfig(self.rect_id, image=self.img_inactive)


class RoundedButton(tk.Canvas):
    def __init__(self, parent, width=200, height=40, radius=20, bg_color="#2e70ff", hover_color="#0042b3", active_color="#2e70ff", text_color="white", text="Button", font=("Helvetica", 12, "bold"), command=None, **kwargs):
        # Background matches the white interior of the card
        super().__init__(parent, width=width, height=height, bg="#ffffff", highlightthickness=0, **kwargs)
        self.btn_width = width
        self.btn_height = height
        self.radius = radius
        self.command = command
        
        self.img_normal = self.create_rounded_image(bg_color)
        self.img_hover = self.create_rounded_image(hover_color)
        self.img_active = self.create_rounded_image(active_color)
        
        self.rect_id = self.create_image(width//2, height//2, image=self.img_normal)
        self.text_id = self.create_text(width/2, height/2, text=text, fill=text_color, font=font)

        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_click)
        self.bind("<ButtonRelease-1>", self.on_release)

    def create_rounded_image(self, fill_color):
        scale = 4
        w, h = self.btn_width * scale, self.btn_height * scale
        r = self.radius * scale
        
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, w-1, h-1), radius=r, fill=fill_color)
        
        img = img.resize((self.btn_width, self.btn_height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def on_enter(self, event):
        self.itemconfig(self.rect_id, image=self.img_hover)
        self.config(cursor="hand2")

    def on_leave(self, event):
        self.itemconfig(self.rect_id, image=self.img_normal)
        self.config(cursor="")

    def on_click(self, event):
        self.itemconfig(self.rect_id, image=self.img_active)

    def on_release(self, event):
        self.itemconfig(self.rect_id, image=self.img_hover)
        if self.command:
            self.command()

# ==========================================
# AUTHENTICATION FRAMES
# ==========================================

class LoginFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#f4f4f9")
        self.controller = controller

        # --- 1. BACKGROUND SLIDESHOW SETUP ---
        self.bg_label = tk.Label(self, bg="#f4f4f9")
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.image_paths = [
            os.path.join(BASE_PATH, "Pictures", "Picture3.jpg"),
            os.path.join(BASE_PATH, "Pictures", "Picture2.jpg"),
            os.path.join(BASE_PATH, "Pictures", "Picture1.jpg"),
            os.path.join(BASE_PATH, "Pictures", "Laguna-Doctors-Hospital-768x512.webp")
        ]
        self.current_image_index = 0
        self.current_photo = None 

        self._resize_timer = None
        self.bind("<Configure>", self.on_resize)

        # --- 2. PREPARE TRANSPARENT SPONSOR LOGOS ---
        self.sponsor_logos = []
        sponsor_files = [
            os.path.join(BASE_PATH, "Pictures", "LSPU.png"),
            os.path.join(BASE_PATH, "Pictures", "CCS.png")
        ]

        for file in sponsor_files:
            try:
                if os.path.exists(file):
                    # Load, resize to 70x70, and convert to RGBA to preserve transparency
                    logo = Image.open(file).convert("RGBA").resize((70, 70), Image.Resampling.LANCZOS)
                    self.sponsor_logos.append(logo)
                else:
                    print(f"File not found: {file}")
            except Exception as e:
                print(f"Could not load sponsor logo {file}: {e}")

        # --- 3. LOGIN CARD ---
        self.card = RoundedCard(self, width=420, height=520, radius=20)
        self.card.place(relx=0.5, rely=0.5, anchor="center")

        header_frame = tk.Frame(self.card.interior, bg="#ffffff")
        header_frame.pack(fill="x", pady=(0, 15))

        self.logo_img = None
        try:
            logo_path = os.path.join(BASE_PATH, "Pictures", "LDH Logo.jpg")
            if os.path.exists(logo_path):
                img = Image.open(logo_path).resize((60, 60), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(header_frame, image=self.logo_img, bg="#ffffff").pack(pady=(0, 5))
        except Exception as e:
            print(f"Could not load logo: {e}")

        tk.Label(header_frame, text="BloodiFind", font=("Helvetica", 20, "bold"), fg="#b91c1c", bg="#ffffff").pack()
        tk.Label(header_frame, text="Sign in to your account", font=("Helvetica", 9), fg="#666666", bg="#ffffff").pack(pady=(5, 0))

        # Email
        tk.Label(self.card.interior, text="Email", bg="#ffffff", font=("Helvetica", 9, "bold")).pack(anchor="w")
        self.email_entry = RoundedFadeEntry(self.card.interior, width=350, height=40, radius=15)
        self.email_entry.pack(pady=(0, 15))
        
        self.email_entry.entry.bind("<FocusIn>", self.card.highlight, add="+")
        self.email_entry.entry.bind("<FocusOut>", self.card.unhighlight, add="+")

        # Password
        tk.Label(self.card.interior, text="Password", bg="#ffffff", font=("Helvetica", 9, "bold")).pack(anchor="w")
        
        self.password_entry = RoundedFadeEntry(self.card.interior, width=350, height=40, radius=15, show="*")
        self.password_entry.pack(pady=(0, 5))
        
        self.password_entry.entry.bind("<FocusIn>", self.card.highlight, add="+")
        self.password_entry.entry.bind("<FocusOut>", self.card.unhighlight, add="+")
        
        toggle_btn = tk.Button(self.password_entry, text="👁", bd=0, bg="#ffffff", activebackground="#ffffff", cursor="hand2", command=lambda: self.toggle_password(self.password_entry))
        toggle_btn.place(x=320, y=9)

        # Forgot Password Link
        forgot_link = tk.Label(self.card.interior, text="Forgot Password?", fg="#0066cc", bg="#ffffff", cursor="hand2", font=("Helvetica", 9))
        forgot_link.pack(anchor="e", pady=(0, 20))
        forgot_link.bind("<Button-1>", lambda e: self.controller.show_frame("ForgotPasswordFrame"))

        # Login Button
        login_btn = RoundedButton(self.card.interior, width=340, height=45, radius=20, text="Sign In", command=self.login)
        login_btn.pack(pady=(15, 15))

        # Switch to Register
        switch_frame = tk.Frame(self.card.interior, bg="#ffffff")
        switch_frame.pack()
        tk.Label(switch_frame, text="Don't have an account?", bg="#ffffff").pack(side="left")
        reg_link = tk.Label(switch_frame, text="Sign Up", fg="#0066cc", bg="#ffffff", cursor="hand2", font=("Helvetica", 9, "bold"))
        reg_link.pack(side="left", padx=5)
        reg_link.bind("<Button-1>", lambda e: controller.show_frame("RegisterFrame"))

        self.update_slideshow()

    def on_resize(self, event):
        if event.widget == self:
            if self._resize_timer:
                self.after_cancel(self._resize_timer)
            self._resize_timer = self.after(200, lambda: self.show_current_image(event.width, event.height))

    def show_current_image(self, width, height):
        if width <= 1 or height <= 1 or not self.image_paths:
            return
            
        try:
            img_path = self.image_paths[self.current_image_index]
            if os.path.exists(img_path):
                img = Image.open(img_path)
                
                img_ratio = img.width / img.height
                screen_ratio = width / height
                
                if screen_ratio > img_ratio:
                    new_width = width
                    new_height = int(width / img_ratio)
                else:
                    new_height = height
                    new_width = int(height * img_ratio)
                    
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                left = (new_width - width) / 2
                top = (new_height - height) / 2
                right = (new_width + width) / 2
                bottom = (new_height + height) / 2
                img = img.crop((left, top, right, bottom))

                overlay = Image.new('RGBA', img.size, (0, 0, 0, 110)) 
                img = img.convert('RGBA')
                img = Image.alpha_composite(img, overlay)

                # --- DRAW SPONSOR LOGOS DIRECTLY UNTO THE BACKGROUND PHOTO ---
                img_w, img_h = img.size
                x_offset = 25  # Starting padding from the left edge
                y_offset = img_h - 95  # Padding from the bottom edge (70px logo height + 25px gap)

                for logo in self.sponsor_logos:
                    # Pasting the logo using its own alpha channel as a mask for true transparency
                    img.paste(logo, (x_offset, y_offset), logo)
                    x_offset += 85  # 70px width + 15px layout spacing between logos

                self.current_photo = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.current_photo)
        except Exception as e:
            print(f"Slideshow error: {e}")

    def update_slideshow(self):
        if self.image_paths:
            self.current_image_index = (self.current_image_index + 1) % len(self.image_paths)
            self.show_current_image(self.winfo_width(), self.winfo_height())
        self.after(5000, self.update_slideshow)

    def toggle_password(self, entry):
        entry.config(show="" if entry.cget("show") == "*" else "*")

    def login(self):
        email = self.email_entry.get().strip().lower()
        password = self.password_entry.get()

        if not email or not password:
            messagebox.showerror("Error", "Please enter both email and password")
            return

        conn = get_db_connection()
        if not conn: return
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user['password'], password):
            if user['is_archived'] == 1:
                messagebox.showerror("Account Deactivated", "Your account is currently deactivated.")
                return
            
            if user['is_verified'] == 0:
                messagebox.showwarning("Unverified Account", "Please verify your email address first.\n\nCheck your inbox for the verification link.")
                return
            
            if user['is_admin'] == 1:
                messagebox.showwarning("Admin Account", "This is an admin account. You can only access it on the web version.")
                return
            
            self.controller.current_user_id = user['id']
            self.controller.current_user_name = user['first_name']
            self.controller.is_admin = user['is_admin']
            
            # --- Send Login Alert Asynchronously ---
            import threading
            threading.Thread(
                target=send_login_alert_email_async, 
                args=(user['email'], user['first_name'], user['id']), 
                daemon=True
            ).start()
            
            self.email_entry.delete(0, tk.END)
            self.password_entry.delete(0, tk.END)
            
            self.controller.show_frame("DashboardFrame")
        else:
            messagebox.showerror("Login Failed", "Invalid email or password.")

class ForgotPasswordFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#ffffff")
        self.controller = controller
        self.target_email = "" 

        # --- 1. CONTINUOUS SLIDESHOW BACKGROUND ---
        self.bg_label = tk.Label(self, bg="#1e293b")
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.image_paths = [
            "Pictures\Picture3.jpg",
            "Pictures\Picture2.jpg",
            "Pictures\Picture1.jpg",
            "Pictures\Laguna-Doctors-Hospital-768x512.webp"
        ]
        self.current_image_index = 0
        self.current_photo = None 

        self._resize_timer = None
        self.bind("<Configure>", self.on_resize)
        self.bind("<Map>", self.on_show)

        # --- 2. CENTER "MODAL" CARD ---
        self.card = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=15, width=450, height=340)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)
        
        self.update_slideshow()

    # ==========================================
    # SLIDESHOW & PAGE SYNC METHODS
    # ==========================================
    def return_to_login(self, event=None):
        """Forces the UI to reset to Step 1 BEFORE switching back to the login screen."""
        self.show_step_1_email()
        self.controller.show_frame("LoginFrame")

    def on_show(self, event):
        try:
            login_frame = self.controller.frames["LoginFrame"]
            self.current_image_index = login_frame.current_image_index
            self.show_current_image(self.winfo_width(), self.winfo_height())
        except KeyError:
            pass
        self.show_step_1_email()

    def on_resize(self, event):
        if event.widget == self:
            if self._resize_timer:
                self.after_cancel(self._resize_timer)
            self._resize_timer = self.after(200, lambda: self.show_current_image(event.width, event.height))

    def show_current_image(self, width, height):
        if width <= 1 or height <= 1 or not self.image_paths: return
        try:
            img_path = self.image_paths[self.current_image_index]
            if os.path.exists(img_path):
                img = Image.open(img_path)
                img_ratio = img.width / img.height
                screen_ratio = width / height
                
                if screen_ratio > img_ratio:
                    new_width = width
                    new_height = int(width / img_ratio)
                else:
                    new_height = height
                    new_width = int(height * img_ratio)
                    
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                left = (new_width - width) / 2
                top = (new_height - height) / 2
                right = (new_width + width) / 2
                bottom = (new_height + height) / 2
                img = img.crop((left, top, right, bottom))

                overlay = Image.new('RGBA', img.size, (0, 0, 0, 160)) 
                img = img.convert('RGBA')
                img = Image.alpha_composite(img, overlay)

                self.current_photo = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.current_photo)
        except Exception as e:
            print(f"Slideshow error: {e}")

    def update_slideshow(self):
        if self.winfo_ismapped() and self.image_paths:
            self.current_image_index = (self.current_image_index + 1) % len(self.image_paths)
            self.show_current_image(self.winfo_width(), self.winfo_height())
        self.after(5000, self.update_slideshow)

    # ==========================================
    # UI COMPONENT HELPERS
    # ==========================================
    def clear_card(self):
        for widget in self.card.winfo_children():
            widget.destroy()

    def build_header(self, title, subtitle):
        header_frame = tk.Frame(self.card, bg="#ffffff")
        header_frame.pack(fill="x", padx=25, pady=(25, 5))
        tk.Label(header_frame, text=title, font=("Helvetica", 18, "bold"), bg="#ffffff", fg="#333333").pack(side="left")
        
        # Binds to the clean exit method to reset on close
        close_btn = tk.Button(header_frame, text="✕", font=("Helvetica", 14), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#ffffff", cursor="hand2", command=self.return_to_login)
        close_btn.pack(side="right")
        
        tk.Label(self.card, text=subtitle, font=("Helvetica", 11), bg="#ffffff", fg="#666666").pack(anchor="w", padx=25, pady=(0, 20))

    # ==========================================
    # STEP 1: REQUEST EMAIL
    # ==========================================
    def show_step_1_email(self):
        self.card.configure(height=340) # Ensure size stays small
        self.clear_card()
        self.build_header("Recover Account", "Enter your email to search for your account.")
        
        email_entry_bg = ctk.CTkFrame(self.card, fg_color="#ffffff", corner_radius=8, border_width=1, border_color="#cccccc", height=45)
        email_entry_bg.pack(fill="x", padx=40, pady=(10, 20))
        email_entry_bg.pack_propagate(False)
        
        email_entry = tk.Entry(email_entry_bg, font=("Helvetica", 11), bg="#ffffff", bd=0, highlightthickness=0, fg="#9ca3af")
        email_entry.pack(fill="both", expand=True, padx=15, pady=12)
        email_entry.insert(0, "Email Address")
        
        def on_focus_in(e):
            if email_entry.get() == "Email Address":
                email_entry.delete(0, tk.END)
                email_entry.config(fg="#333333") 

        def on_focus_out(e):
            if not email_entry.get().strip():
                email_entry.insert(0, "Email Address")
                email_entry.config(fg="#9ca3af") 

        email_entry.bind("<FocusIn>", on_focus_in)
        email_entry.bind("<FocusOut>", on_focus_out)

        def verify_email():
            email = email_entry.get().strip().lower()
            if not email or email == "Email Address":
                messagebox.showwarning("Input Required", "Please enter an email address.")
                return
                
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT first_name FROM users WHERE email = %s", (email,))
            user = cursor.fetchone()
            conn.close()
            
            if user:
                self.target_email = email
                if self.generate_and_send_otp(email, user['first_name']):
                    self.show_step_2_otp()
            else:
                messagebox.showerror("Not Found", "No account found with that email address.")

        find_btn = ctk.CTkButton(self.card, text="Find Account", font=("Helvetica", 13, "bold"), fg_color="#e10000", hover_color="#cc0000", text_color="#ffffff", corner_radius=8, height=42, command=verify_email)
        find_btn.pack(fill="x", padx=40, pady=(0, 15))
        
        back_btn = tk.Label(self.card, text="Back to Login", font=("Helvetica", 10, "bold"), bg="#ffffff", fg="#e10000", cursor="hand2")
        back_btn.pack()
        back_btn.bind("<Button-1>", self.return_to_login)

    # ==========================================
    # STEP 2: VERIFY OTP
    # ==========================================
    def show_step_2_otp(self):
        self.card.configure(height=340) # Ensure size stays small
        self.clear_card()
        self.build_header("Enter Verification Code", "We sent a 6-digit code to your email.")
        
        otp_entry_bg = ctk.CTkFrame(self.card, fg_color="#ffffff", corner_radius=8, border_width=1, border_color="#cccccc", height=45)
        otp_entry_bg.pack(fill="x", padx=40, pady=(10, 20))
        otp_entry_bg.pack_propagate(False)
        
        otp_entry = tk.Entry(otp_entry_bg, font=("Helvetica", 14, "bold"), justify="center", bg="#ffffff", bd=0, highlightthickness=0, fg="#9ca3af")
        otp_entry.pack(fill="both", expand=True, padx=15, pady=10)
        otp_entry.insert(0, "OTP Code")
        
        def on_focus_in(e):
            if otp_entry.get() == "OTP Code":
                otp_entry.delete(0, tk.END)
                otp_entry.config(fg="#333333")

        def on_focus_out(e):
            if not otp_entry.get().strip():
                otp_entry.insert(0, "OTP Code")
                otp_entry.config(fg="#9ca3af")

        otp_entry.bind("<FocusIn>", on_focus_in)
        otp_entry.bind("<FocusOut>", on_focus_out)

        def validate_otp():
            entered_otp = otp_entry.get().strip()
            
            if not entered_otp or entered_otp == "OTP Code":
                messagebox.showwarning("Input Required", "Please enter the OTP sent to your email.")
                return
                
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT id FROM password_resets 
                WHERE email = %s AND otp = %s AND expires_at > NOW() 
                ORDER BY created_at DESC LIMIT 1
            """, (self.target_email, entered_otp))
            valid_otp = cursor.fetchone()
            
            if valid_otp:
                # ONE-TIME USE: Delete the specific OTP immediately so it cannot be used again
                cursor.execute("DELETE FROM password_resets WHERE id = %s", (valid_otp['id'],))
                conn.commit()
                conn.close()
                self.show_step_3_password()
            else:
                conn.close()
                messagebox.showerror("Invalid OTP", "The OTP code is incorrect or has expired.")

        def resend_code():
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT first_name FROM users WHERE email = %s", (self.target_email,))
            user = cursor.fetchone()
            conn.close()
            if user:
                self.generate_and_send_otp(self.target_email, user['first_name'])
                messagebox.showinfo("OTP Sent", "A new OTP code has been sent to your email.")

        verify_btn = ctk.CTkButton(self.card, text="Verify Code", font=("Helvetica", 13, "bold"), fg_color="#e10000", hover_color="#cc0000", text_color="#ffffff", corner_radius=8, height=42, command=validate_otp)
        verify_btn.pack(fill="x", padx=40, pady=(0, 15))
        
        resend_btn = tk.Label(self.card, text="Resend Code", font=("Helvetica", 10, "bold"), bg="#ffffff", fg="#e10000", cursor="hand2")
        resend_btn.pack()
        resend_btn.bind("<Button-1>", lambda e: resend_code())

    # ==========================================
    # STEP 3: NEW PASSWORD
    # ==========================================
    def show_step_3_password(self):
        self.card.configure(height=480) # Expand height to fit the guide!
        self.clear_card()
        self.build_header("Reset Password", "Create a new strong password.")
        
        self.pw_entry_ref = None

        def create_pw_entry(placeholder_text, is_primary=False):
            bg = ctk.CTkFrame(self.card, fg_color="#ffffff", corner_radius=8, border_width=1, border_color="#cccccc", height=42)
            bg.pack(fill="x", padx=40, pady=(0, 10))
            bg.pack_propagate(False)
            
            entry = tk.Entry(bg, font=("Helvetica", 11), bg="#ffffff", bd=0, highlightthickness=0, fg="#9ca3af")
            entry.pack(side="left", fill="both", expand=True, padx=(15, 5), pady=10)
            entry.insert(0, placeholder_text)
            
            def toggle_show():
                if entry.get() != placeholder_text:
                    entry.config(show="" if entry.cget("show") == "*" else "*")
            
            toggle_btn = tk.Button(bg, text="👁", bd=0, bg="#ffffff", activebackground="#ffffff", fg="#999999", cursor="hand2", command=toggle_show)
            toggle_btn.pack(side="right", padx=10)
            
            def on_focus_in(e):
                if entry.get() == placeholder_text:
                    entry.delete(0, tk.END)
                    entry.config(fg="#333333", show="*") 
                if is_primary: self.check_password_strength()
                    
            def on_focus_out(e):
                if not entry.get().strip():
                    entry.config(fg="#9ca3af", show="") 
                    entry.insert(0, placeholder_text)
                if is_primary: self.check_password_strength()
                    
            entry.bind("<FocusIn>", on_focus_in)
            entry.bind("<FocusOut>", on_focus_out)
            
            if is_primary:
                entry.bind("<KeyRelease>", self.check_password_strength)
                self.pw_entry_ref = entry
                
            return entry

        pw_entry = create_pw_entry("New Password", is_primary=True)
        confirm_entry = create_pw_entry("Confirm Password")

        # --- Dynamic Password Guide ---
        self.guide_frame = ctk.CTkFrame(self.card, fg_color="#f8fafc", corner_radius=8, border_width=1, border_color="#e2e8f0")
        self.guide_frame.pack(fill="x", padx=40, pady=(0, 15))
        
        tk.Label(self.guide_frame, text="🔒 Password Requirements:", font=("Helvetica", 9, "bold"), fg="#475569", bg="#f8fafc", anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        
        self.req_lbl_len = tk.Label(self.guide_frame, text="• At least 8 characters", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_len.pack(fill="x", padx=15, pady=1)
        
        self.req_lbl_upper = tk.Label(self.guide_frame, text="• 1 uppercase letter", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_upper.pack(fill="x", padx=15, pady=1)
        
        self.req_lbl_num = tk.Label(self.guide_frame, text="• 1 number", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_num.pack(fill="x", padx=15, pady=1)
        
        self.req_lbl_spec = tk.Label(self.guide_frame, text="• 1 special character", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_spec.pack(fill="x", padx=15, pady=1)
        
        tk.Frame(self.guide_frame, height=5, bg="#f8fafc").pack()

        def update_password():
            import re
            pw = pw_entry.get()
            confirm = confirm_entry.get()
            
            if pw == "New Password" or confirm == "Confirm Password":
                messagebox.showwarning("Error", "Please fill in both fields.")
                return
            if pw != confirm:
                messagebox.showerror("Error", "Passwords do not match.")
                return
                
            password_pattern = r"^(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$"
            if not re.match(password_pattern, pw):
                messagebox.showerror("Weak Password", "Password does not meet the requirements. Please follow the guide.")
                return

            hashed_pw = generate_password_hash(pw)
            
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("UPDATE users SET password = %s WHERE email = %s", (hashed_pw, self.target_email))
                cursor.execute("DELETE FROM password_resets WHERE email = %s", (self.target_email,))
                conn.commit()
                messagebox.showinfo("Success", "Your password has been reset successfully. You can now log in.")
                self.return_to_login() # Automatically reset the frame after success
            except Exception as e:
                messagebox.showerror("Database Error", f"Failed to update password: {e}")
            finally:
                cursor.close()
                conn.close()

        update_btn = ctk.CTkButton(self.card, text="Update Password", font=("Helvetica", 13, "bold"), fg_color="#e10000", hover_color="#cc0000", text_color="#ffffff", corner_radius=8, height=42, command=update_password)
        update_btn.pack(fill="x", padx=40, pady=(0, 0))

    # ==========================================
    # PASSWORD STRENGTH CHECKER
    # ==========================================
    def check_password_strength(self, event=None):
        if not hasattr(self, 'pw_entry_ref') or not self.pw_entry_ref: return
        
        pw = self.pw_entry_ref.get()
        if pw == "New Password": 
            pw = ""
            
        import re
        length_ok = len(pw) >= 8
        upper_ok = bool(re.search(r'[A-Z]', pw))
        num_ok = bool(re.search(r'\d', pw))
        spec_ok = bool(re.search(r'[^A-Za-z0-9]', pw))
        
        self.req_lbl_len.config(fg="#16a34a" if length_ok else "#64748b", text="✓ At least 8 characters" if length_ok else "• At least 8 characters")
        self.req_lbl_upper.config(fg="#16a34a" if upper_ok else "#64748b", text="✓ 1 uppercase letter" if upper_ok else "• 1 uppercase letter")
        self.req_lbl_num.config(fg="#16a34a" if num_ok else "#64748b", text="✓ 1 number" if num_ok else "• 1 number")
        self.req_lbl_spec.config(fg="#16a34a" if spec_ok else "#64748b", text="✓ 1 special character" if spec_ok else "• 1 special character")

    # ==========================================
    # UTILS: EMAIL & DATABASE
    # ==========================================
    def send_otp_email_async(self, recipient_email, first_name, otp_code):
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        import os
        try:
            template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Email Templates", "forgot_password.html")
            with open(template_path, 'r', encoding='utf-8') as file:
                html_content = file.read()
            
            html_content = html_content.replace("{{ first_name }}", first_name).replace("{{ otp_code }}", str(otp_code))
            
            sender_email = "bloodifind.app@gmail.com"
            sender_password = "gvvh euyc gppp irii" 
            
            msg = MIMEMultipart('alternative')
            msg['Subject'] = "Bloodifind - Password Reset OTP"
            msg['From'] = f"Bloodifind <{sender_email}>"
            msg['To'] = recipient_email
            msg.attach(MIMEText(html_content, 'html'))
            
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(sender_email, sender_password)
                server.sendmail(sender_email, recipient_email, msg.as_string())
        except Exception as e:
            print(f"Failed to send OTP email: {e}")

    def generate_and_send_otp(self, email, first_name):
        import random, threading
        otp_code = str(random.randint(100000, 999999))
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO password_resets (email, otp, expires_at) VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL 15 MINUTE))", (email, otp_code))
            conn.commit()
            threading.Thread(target=self.send_otp_email_async, args=(email, first_name, otp_code), daemon=True).start()
            return True
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate OTP: {e}")
            return False
        finally:
            cursor.close()
            conn.close()


class RoundedScrollbar(tk.Canvas):
    def __init__(self, parent, command=None, **kwargs):
        # Set background to a dark grey to match the track in your target image
        super().__init__(parent, width=12, highlightthickness=0, bg="#ffffff", **kwargs)
        self.command = command
        self.radius = 5
        self.handle_color = "#888888"  # Medium grey for the pill handle
        
        # Initialize handle
        self.handle = self.create_polygon([0,0,0,0], fill=self.handle_color, smooth=True)
        
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<Button-1>", self.on_drag)

    def set(self, low, high):
        """Update handle position and size based on canvas scroll."""
        height = self.winfo_height()
        if height <= 1: return
        
        # Calculate vertical positions based on the visible fraction of content
        y1 = float(low) * height
        y2 = float(high) * height
        
        # Ensure a minimum height for the handle so it's always easy to grab
        if (y2 - y1) < 30:
            y2 = y1 + 30
            
        # Horizontal margins for the handle within the 12px track
        x1, x2 = 2, 10
        
        # Create the pill shape
        points = [
            x1+self.radius, y1, x2-self.radius, y1, x2, y1, x2, y1+self.radius, 
            x2, y2-self.radius, x2, y2, x2-self.radius, y2, x1+self.radius, y2, 
            x1, y2, x1, y2-self.radius, x1, y1+self.radius, x1, y1
        ]
        self.coords(self.handle, *points)

    def on_drag(self, event):
        """Allows dragging the custom handle to scroll."""
        if self.command:
            fraction = event.y / self.winfo_height()
            fraction = max(0, min(1, fraction)) # Keep within 0.0 - 1.0
            self.command("moveto", fraction)

class RegisterFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#1e293b")
        self.controller = controller
        self.entries = {}
        self.active_dropdown_close = None 
        self.terms_var = tk.BooleanVar(value=False)

        # --- 1. CONTINUOUS SLIDESHOW BACKGROUND ---
        self.bg_label = tk.Label(self, bg="#1e293b")
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.image_paths = [
            "Pictures\Picture3.jpg",
            "Pictures\Picture2.jpg",
            "Pictures\Picture1.jpg",
            "Pictures\Laguna-Doctors-Hospital-768x512.webp"
        ]
        self.current_image_index = 0
        self.current_photo = None 

        self._resize_timer = None
        self.bind("<Configure>", self.on_resize)

        # --- 2. REGISTRATION CARD ---
        self.card_container = RoundedCard(self, width=450, height=650, radius=20)
        self.card_container.place(relx=0.5, rely=0.5, anchor="center")

        # Header Area
        header_frame = tk.Frame(self.card_container.interior, bg="#ffffff")
        header_frame.pack(fill="x", pady=(5, 10))

        self.logo_img = None
        try:
            if os.path.exists(LOGO_FILE):
                img = Image.open(LOGO_FILE).resize((60, 60), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(header_frame, image=self.logo_img, bg="#ffffff").pack(pady=(0, 5))
        except: pass

        tk.Label(header_frame, text="BloodiFind", font=("Helvetica", 22, "bold"), fg="#b91c1c", bg="#ffffff").pack()
        tk.Label(header_frame, text="Sign up", font=("Helvetica", 14, "bold"), bg="#ffffff").pack(anchor="w", pady=(10, 0))
        tk.Label(header_frame, text="Start donating blood and saving lives", font=("Helvetica", 9), fg="#666666", bg="#ffffff").pack(anchor="w")

        # Main Scrollable Form Area
        self.canvas = tk.Canvas(self.card_container.interior, bg="#ffffff", highlightthickness=0)
        
        def on_scrollbar_drag(*args):
            self.close_active_dropdown()
            self.canvas.yview(*args)
            
        self.scrollbar = RoundedScrollbar(self.card_container.interior, command=on_scrollbar_drag)
        self.form_frame = tk.Frame(self.canvas, bg="#ffffff", padx=10)

        self.form_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.form_frame, anchor="nw", width=380)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y", padx=(2, 5), pady=20)

        self.canvas.bind("<Button-1>", self.close_active_dropdown, add="+")
        self.form_frame.bind("<Button-1>", self.close_active_dropdown, add="+")

        # Main Mousewheel Handler
        def _on_mousewheel(event):
            self.close_active_dropdown() 
            if getattr(event, 'delta', 0) != 0:
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                if getattr(event, 'num', None) == 4: self.canvas.yview_scroll(-1, "units")
                elif getattr(event, 'num', None) == 5: self.canvas.yview_scroll(1, "units")

        def _bind_mouse(event):
            self.canvas.bind_all("<MouseWheel>", _on_mousewheel)
            self.canvas.bind_all("<Button-4>", _on_mousewheel)
            self.canvas.bind_all("<Button-5>", _on_mousewheel)

        def _unbind_mouse(event):
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")

        self.bind("<Enter>", _bind_mouse)
        self.bind("<Leave>", _unbind_mouse)
        self.main_mousewheel_func = _on_mousewheel

        # --- FORM FIELDS ---
        self.create_dropdown("User Type", ["Donor", "Recipient"])
        self.create_input("First Name", is_name=True)
        self.create_input("Last Name", is_name=True)
        self.create_input("Email")
        self.create_dropdown("Blood Type", ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"])
        
        self.create_dropdown("Barangay", [
            "Alipit", "Bagumbayan", "Barangay I", "Barangay II", "Barangay III", 
            "Barangay IV", "Barangay V", "Bubukal", "Calios", "Duhat", 
            "Gatid", "Jasaan", "Labuin", "Malinao", "Oogong", 
            "Pagsawitan", "Palasan", "Patimbao", "San Jose", "San Juan", 
            "San Pablo Norte", "San Pablo Sur", "Santisima Cruz", 
            "Santo Angel Central", "Santo Angel Norte", "Santo Angel Sur"
        ])

        self.create_password_input("Password")
        self.create_password_input("Confirm Password")

        # --- Dynamic Password Guide ---
        self.guide_frame = ctk.CTkFrame(self.form_frame, fg_color="#f8fafc", corner_radius=8, border_width=1, border_color="#e2e8f0")
        self.guide_frame.pack(fill="x", pady=(0, 10))
        
        tk.Label(self.guide_frame, text="🔒 Password Requirements:", font=("Helvetica", 9, "bold"), fg="#475569", bg="#f8fafc", anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        
        self.req_lbl_len = tk.Label(self.guide_frame, text="• At least 8 characters", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_len.pack(fill="x", padx=15, pady=1)
        
        self.req_lbl_upper = tk.Label(self.guide_frame, text="• 1 uppercase letter", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_upper.pack(fill="x", padx=15, pady=1)
        
        self.req_lbl_num = tk.Label(self.guide_frame, text="• 1 number", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_num.pack(fill="x", padx=15, pady=1)
        
        self.req_lbl_spec = tk.Label(self.guide_frame, text="• 1 special character", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_spec.pack(fill="x", padx=15, pady=1)
        
        tk.Frame(self.guide_frame, height=5, bg="#f8fafc").pack() 
        
        self.entries["Password"].entry.bind("<KeyRelease>", self.check_password_strength, add="+")

        # --- Terms and Privacy Checkbox ---
        terms_frame = tk.Frame(self.form_frame, bg="#ffffff")
        terms_frame.pack(anchor="w", pady=(5, 10))
        
        cb = tk.Checkbutton(terms_frame, variable=self.terms_var, bg="#ffffff", activebackground="#ffffff", bd=0, highlightthickness=0, cursor="hand2")
        cb.pack(side="left")
        
        lbl_agree = tk.Label(terms_frame, text="I agree to the ", bg="#ffffff", font=("Helvetica", 9), fg="#333333")
        lbl_agree.pack(side="left", padx=(0, 0))
        
        # Link to external frames instead of popups!
        lbl_tos = tk.Label(terms_frame, text="Terms of Service", fg="#0066cc", bg="#ffffff", font=("Helvetica", 9, "bold", "underline"), cursor="hand2")
        lbl_tos.pack(side="left", padx=(0, 0))
        lbl_tos.bind("<Button-1>", lambda e: controller.show_frame("TermsOfServiceFrame"))
        
        lbl_and = tk.Label(terms_frame, text=" & ", bg="#ffffff", font=("Helvetica", 9), fg="#333333")
        lbl_and.pack(side="left", padx=(0, 0))
        
        lbl_priv = tk.Label(terms_frame, text="Privacy Policy", fg="#0066cc", bg="#ffffff", font=("Helvetica", 9, "bold", "underline"), cursor="hand2")
        lbl_priv.pack(side="left", padx=(0, 0))
        lbl_priv.bind("<Button-1>", lambda e: controller.show_frame("PrivacyPolicyFrame"))

        reg_btn = RoundedButton(self.form_frame, width=340, height=45, radius=20, text="Create Account", command=self.open_confirm_modal)
        reg_btn.pack(pady=(15, 10))

        switch_frame = tk.Frame(self.form_frame, bg="#ffffff")
        switch_frame.pack(pady=(0, 20))
        tk.Label(switch_frame, text="Already have an account?", bg="#ffffff").pack(side="left")
        log_link = tk.Label(switch_frame, text="Log In", fg="#0066cc", bg="#ffffff", cursor="hand2", font=("Helvetica", 9, "bold"))
        log_link.pack(side="left", padx=5)
        log_link.bind("<Button-1>", lambda e: controller.show_frame("LoginFrame"))

        # Start the slideshow loop
        self.update_slideshow()

    # ==========================================
    # SLIDESHOW METHODS
    # ==========================================
    def on_resize(self, event):
        if event.widget == self:
            if self._resize_timer:
                self.after_cancel(self._resize_timer)
            self._resize_timer = self.after(200, lambda: self.show_current_image(event.width, event.height))

    def show_current_image(self, width, height):
        if width <= 1 or height <= 1 or not self.image_paths: return
            
        try:
            img_path = self.image_paths[self.current_image_index]
            if os.path.exists(img_path):
                img = Image.open(img_path)
                img_ratio = img.width / img.height
                screen_ratio = width / height
                
                if screen_ratio > img_ratio:
                    new_width = width
                    new_height = int(width / img_ratio)
                else:
                    new_height = height
                    new_width = int(height * img_ratio)
                    
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                left = (new_width - width) / 2
                top = (new_height - height) / 2
                right = (new_width + width) / 2
                bottom = (new_height + height) / 2
                img = img.crop((left, top, right, bottom))

                overlay = Image.new('RGBA', img.size, (0, 0, 0, 110)) 
                img = img.convert('RGBA')
                img = Image.alpha_composite(img, overlay)

                self.current_photo = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.current_photo)
        except Exception as e: print(f"Slideshow error: {e}")

    def update_slideshow(self):
        if self.image_paths:
            self.current_image_index = (self.current_image_index + 1) % len(self.image_paths)
            self.show_current_image(self.winfo_width(), self.winfo_height())
        self.after(5000, self.update_slideshow)

    # ==========================================
    # PASSWORD STRENGTH CHECKER
    # ==========================================
    def check_password_strength(self, event=None):
        pw = self.entries["Password"].get()
        import re
        
        length_ok = len(pw) >= 8
        upper_ok = bool(re.search(r'[A-Z]', pw))
        num_ok = bool(re.search(r'\d', pw))
        spec_ok = bool(re.search(r'[^A-Za-z0-9]', pw))
        
        self.req_lbl_len.config(fg="#16a34a" if length_ok else "#64748b", text="✓ At least 8 characters" if length_ok else "• At least 8 characters")
        self.req_lbl_upper.config(fg="#16a34a" if upper_ok else "#64748b", text="✓ 1 uppercase letter" if upper_ok else "• 1 uppercase letter")
        self.req_lbl_num.config(fg="#16a34a" if num_ok else "#64748b", text="✓ 1 number" if num_ok else "• 1 number")
        self.req_lbl_spec.config(fg="#16a34a" if spec_ok else "#64748b", text="✓ 1 special character" if spec_ok else "• 1 special character")

    # ==========================================
    # BACKGROUND IMAGE LOADER HELPER
    # ==========================================
    def apply_modal_background(self, canvas_overlay, parent_window=None):
        """Helper function to cleanly load and run a slideshow background for modals"""
        from PIL import Image, ImageTk
        import os

        canvas_overlay.bg_image_id = None
        canvas_overlay.modal_image_index = getattr(self, 'current_image_index', 0)
        canvas_overlay._modal_resize_timer = None

        def render_modal_bg(width, height):
            if width <= 1 or height <= 1 or not hasattr(self, 'image_paths') or not self.image_paths: 
                return
            try:
                img_path = self.image_paths[canvas_overlay.modal_image_index]
                if os.path.exists(img_path):
                    img = Image.open(img_path)
                    img_ratio = img.width / img.height
                    canvas_ratio = width / height
                    
                    if canvas_ratio > img_ratio:
                        new_width = width
                        new_height = int(width / img_ratio)
                    else:
                        new_height = height
                        new_width = int(height * img_ratio)
                        
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                    
                    left = (new_width - width) / 2
                    top = (new_height - height) / 2
                    right = (new_width + width) / 2
                    bottom = (new_height + height) / 2
                    img = img.crop((left, top, right, bottom))
                    
                    dark_overlay = Image.new('RGBA', img.size, (0, 0, 0, 160))
                    img = img.convert('RGBA')
                    img = Image.alpha_composite(img, dark_overlay)
                    
                    canvas_overlay.bg_photo = ImageTk.PhotoImage(img)
                    
                    if canvas_overlay.bg_image_id is None:
                        canvas_overlay.bg_image_id = canvas_overlay.create_image(0, 0, image=canvas_overlay.bg_photo, anchor="nw")
                        # Show window only after rendering to prevent flash
                        if parent_window:
                            parent_window.attributes("-alpha", 1.0)
                    else:
                        canvas_overlay.itemconfig(canvas_overlay.bg_image_id, image=canvas_overlay.bg_photo)
                        
                    canvas_overlay.tag_lower(canvas_overlay.bg_image_id)
            except Exception as e:
                print(f"Modal background error: {e}")
                canvas_overlay.configure(bg="#1e293b")
                if parent_window:
                    parent_window.attributes("-alpha", 1.0)

        def on_resize(event):
            if canvas_overlay._modal_resize_timer:
                canvas_overlay.after_cancel(canvas_overlay._modal_resize_timer)
            canvas_overlay._modal_resize_timer = canvas_overlay.after(100, lambda: render_modal_bg(event.width, event.height))

        def update_modal_slideshow():
            if not canvas_overlay.winfo_exists(): return 
            if hasattr(self, 'image_paths') and self.image_paths:
                canvas_overlay.modal_image_index = (canvas_overlay.modal_image_index + 1) % len(self.image_paths)
                render_modal_bg(canvas_overlay.winfo_width(), canvas_overlay.winfo_height())
            canvas_overlay.after(5000, update_modal_slideshow)

        canvas_overlay.bind("<Configure>", on_resize)
        canvas_overlay.after(5000, update_modal_slideshow)

    # ==========================================
    # REGISTRATION CONFIRMATION MODAL
    # ==========================================
    def show_confirmation_modal(self, details_dict):
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        import threading
        import os

        root = self.winfo_toplevel()
        
        # Start the modal completely invisible to hide the white flash
        confirm_window = tk.Toplevel(root)
        confirm_window.attributes("-alpha", 0.0) 
        confirm_window.overrideredirect(True)
        confirm_window.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
        
        overlay = tk.Canvas(confirm_window, highlightthickness=0, bd=0)
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        
        # Load the slideshow and reveal the window once ready
        self.apply_modal_background(overlay, parent_window=confirm_window)
        
        overlay.bind("<Button-1>", lambda e: "break")
        def block_scroll(e): return "break"
        overlay.bind("<MouseWheel>", block_scroll)
        
        modal_w, modal_h = 450, 420
        modal_frame = tk.Frame(overlay, bg="#ffffff", highlightthickness=1, highlightbackground="#e5e7eb")
        modal_frame.place(relx=0.5, rely=0.5, anchor="center", width=modal_w, height=modal_h)
        
        title_lbl = tk.Label(modal_frame, text="Confirm Registration Details", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#111827")
        title_lbl.pack(pady=(25, 15))
        
        separator = tk.Frame(modal_frame, bg="#f3f4f6", height=2)
        separator.pack(fill="x", padx=20, pady=(0, 15))
        
        details_frame = tk.Frame(modal_frame, bg="#ffffff")
        details_frame.pack(fill="both", expand=True, padx=40)
        
        details_frame.columnconfigure(0, weight=1)
        details_frame.columnconfigure(1, weight=2)
        
        row = 0
        for key, value in details_dict.items():
            lbl_key = tk.Label(details_frame, text=f"{key}:", font=("Helvetica", 11, "bold"), bg="#ffffff", fg="#4b5563", anchor="w")
            lbl_key.grid(row=row, column=0, sticky="w", pady=6)
            
            lbl_val = tk.Label(details_frame, text=str(value), font=("Helvetica", 11), bg="#ffffff", fg="#111827", anchor="w")
            lbl_val.grid(row=row, column=1, sticky="w", pady=6)
            row += 1

        btn_frame = tk.Frame(modal_frame, bg="#ffffff")
        btn_frame.pack(fill="x", pady=25)
        
        def on_cancel():
            confirm_window.destroy()
            
        def send_email_async(receiver_email, user_name):
            try:
                template_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Email Templates\email_verification.html")
                with open(template_path, 'r', encoding='utf-8') as file:
                    html_content = file.read()
                
                token = serializer.dumps(receiver_email, salt=SECURITY_PASSWORD_SALT)
                confirm_url = f"http://127.0.0.1:5000/verify?token={token}"
                
                html_content = html_content.replace("{{ first_name }}", user_name)
                html_content = html_content.replace("{{ confirm_url }}", confirm_url)
                
                sender_email = "bloodifind.app@gmail.com"
                sender_password = "gvvh euyc gppp irii"
                
                msg = MIMEMultipart('alternative')
                msg['Subject'] = "Welcome to Bloodifind - Account Verified"
                msg['From'] = f"Bloodifind <{sender_email}>"
                msg['To'] = receiver_email
                
                part = MIMEText(html_content, 'html')
                msg.attach(part)
                
                with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                    server.login(sender_email, sender_password)
                    server.sendmail(sender_email, receiver_email, msg.as_string())
                    
                print(f"Verification email successfully sent to {receiver_email}")
            except Exception as e:
                print(f"Failed to send email: {e}")

        def on_confirm():
            confirm_window.destroy()
            self.execute_registration()
            
            receiver_email = details_dict.get("Email")
            user_name = details_dict.get("Name", "User")
            
            if receiver_email:
                email_thread = threading.Thread(target=send_email_async, args=(receiver_email, user_name))
                email_thread.daemon = True
                email_thread.start()
            
        cancel_btn = ctk.CTkButton(btn_frame, text="Cancel", font=("Helvetica", 12, "bold"), 
                                  fg_color="#ffffff", text_color="#374151", border_width=1, border_color="#d1d5db", 
                                  hover_color="#f9fafb", corner_radius=8, height=40, width=120, command=on_cancel)
        cancel_btn.pack(side="left", expand=True, anchor="e", padx=(0, 10))
        
        confirm_btn = ctk.CTkButton(btn_frame, text="Confirm", font=("Helvetica", 12, "bold"), 
                                fg_color="#2563eb", hover_color="#1d4ed8", text_color="#ffffff", 
                                corner_radius=8, height=40, width=120, command=on_confirm)
        confirm_btn.pack(side="right", expand=True, anchor="w", padx=(10, 0))
        confirm_btn.pack(side="right", expand=True, anchor="w", padx=(10, 0))

    # ==========================================
    # UI COMPONENT GENERATORS 
    # ==========================================
    def close_active_dropdown(self, event=None):
        if getattr(self, 'active_dropdown_close', None):
            try: self.active_dropdown_close()
            except Exception: pass

    def validate_name(self, text_if_allowed):
        import re
        if re.match(r'^[a-zA-Z\s]*$', text_if_allowed):
            return True
        return False

    def auto_capitalize(self, event):
        # Ignore navigation and control keys to prevent cursor jumping issues
        if event.keysym in ("Left", "Right", "Up", "Down", "BackSpace", "Delete", "Home", "End", "Shift_L", "Shift_R", "Tab"):
            return
            
        entry = event.widget
        current_text = entry.get()
        
        if not current_text:
            return
            
        # .title() automatically capitalizes the first letter of each word and lowercases the rest
        new_text = current_text.title()
        
        # Only update if there's a change to prevent unnecessary screen updates
        if current_text != new_text:
            cursor_pos = entry.index(tk.INSERT)
            entry.delete(0, tk.END)
            entry.insert(0, new_text)
            entry.icursor(cursor_pos)

    def create_input(self, label_text, is_name=False):
        tk.Label(self.form_frame, text=label_text, bg="#ffffff", font=("Helvetica", 9, "bold")).pack(anchor="w", pady=(5, 0))
        entry = RoundedFadeEntry(self.form_frame, width=340, height=40, radius=15)
        entry.pack(pady=(0, 5))
        self.entries[label_text] = entry

        if is_name:
            vcmd = (self.register(self.validate_name), '%P')
            entry.entry.config(validate="key", validatecommand=vcmd)
            entry.entry.bind("<KeyRelease>", self.auto_capitalize, add="+")

        entry.bind("<Button-1>", self.close_active_dropdown, add="+")
        entry.bind("<FocusIn>", self.close_active_dropdown, add="+")
        try:
            for child in entry.winfo_children():
                child.bind("<Button-1>", self.close_active_dropdown, add="+")
                child.bind("<FocusIn>", self.close_active_dropdown, add="+")
        except Exception: pass

    def create_password_input(self, label_text):
        tk.Label(self.form_frame, text=label_text, bg="#ffffff", font=("Helvetica", 9, "bold")).pack(anchor="w", pady=(5, 0))
        entry = RoundedFadeEntry(self.form_frame, width=340, height=40, radius=15, show="*")
        entry.pack(pady=(0, 5))
        
        toggle_btn = tk.Button(entry, text="👁", bd=0, bg="#ffffff", activebackground="#ffffff", cursor="hand2", command=lambda: self.toggle_password(entry))
        toggle_btn.place(x=310, y=9)
        self.entries[label_text] = entry

        entry.bind("<Button-1>", self.close_active_dropdown, add="+")
        entry.bind("<FocusIn>", self.close_active_dropdown, add="+")
        toggle_btn.bind("<Button-1>", self.close_active_dropdown, add="+")
        try:
            for child in entry.winfo_children():
                child.bind("<Button-1>", self.close_active_dropdown, add="+")
                child.bind("<FocusIn>", self.close_active_dropdown, add="+")
        except Exception: pass

    def create_smooth_rect(self, width, height, radius, fill_color, outline_color):
        scale = 4
        img = Image.new("RGBA", (width * scale, height * scale), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, (width * scale)-1, (height * scale)-1), radius=radius*scale, fill=fill_color, outline=outline_color, width=1*scale)
        return ImageTk.PhotoImage(img.resize((width, height), Image.Resampling.LANCZOS))

    def create_dropdown(self, label_text, options):
        tk.Label(self.form_frame, text=label_text, bg="#ffffff", font=("Helvetica", 9, "bold")).pack(anchor="w", pady=(5, 0))
        
        wrapper = tk.Canvas(self.form_frame, width=340, height=40, bg="#ffffff", highlightthickness=0)
        wrapper.pack(pady=(0, 5))
        
        radius = 15 
        wrapper.img_normal = self.create_smooth_rect(338, 38, radius, "#ffffff", "#cccccc")
        wrapper.img_active = self.create_smooth_rect(338, 38, radius, "#ffffff", "#7ac3ff")
        
        rect_id = wrapper.create_image(170, 20, image=wrapper.img_normal)
        
        current_val = tk.StringVar(value=f"Select {label_text}")
        display_lbl = tk.Label(wrapper, textvariable=current_val, font=("Helvetica", 10), bg="#ffffff", fg="#666666")
        wrapper.create_window(20, 20, window=display_lbl, anchor="w")
        
        arrow_lbl = tk.Label(wrapper, text="▼", font=("Helvetica", 8), bg="#ffffff", fg="#666666")
        wrapper.create_window(315, 20, window=arrow_lbl)

        popup = tk.Frame(self.winfo_toplevel(), bg="#ffffff", highlightthickness=1, highlightbackground="#cccccc")

        calc_h = min(len(options) * 38, 150)
        list_canvas = tk.Canvas(popup, bg="#ffffff", highlightthickness=0, width=320, height=calc_h)
        list_scroll = RoundedScrollbar(popup, command=list_canvas.yview)
        list_frame = tk.Frame(list_canvas, bg="#ffffff")

        list_frame.bind("<Configure>", lambda e: list_canvas.configure(scrollregion=list_canvas.bbox("all")))
        list_canvas.create_window((0, 0), window=list_frame, anchor="nw", width=320)
        list_canvas.configure(yscrollcommand=list_scroll.set)
        
        list_canvas.pack(side="left", fill="both", expand=True)
        if len(options) > 4:
            list_scroll.pack(side="right", fill="y", padx=2, pady=5)

        def _scroll_dropdown(event):
            if not popup.winfo_ismapped(): return
            if hasattr(event, 'delta') and event.delta != 0:
                direction = -1 if event.delta > 0 else 1
                list_canvas.yview_scroll(direction, "units")
            elif hasattr(event, 'num'): 
                if event.num == 4: list_canvas.yview_scroll(-1, "units")
                elif event.num == 5: list_canvas.yview_scroll(1, "units")
            return "break" 

        list_canvas.bind("<MouseWheel>", _scroll_dropdown)
        list_canvas.bind("<Button-4>", _scroll_dropdown)
        list_canvas.bind("<Button-5>", _scroll_dropdown)
        list_frame.bind("<MouseWheel>", _scroll_dropdown)
        list_frame.bind("<Button-4>", _scroll_dropdown)
        list_frame.bind("<Button-5>", _scroll_dropdown)

        def close_this_dropdown():
            if popup.winfo_ismapped():
                popup.place_forget()
                wrapper.itemconfig(rect_id, image=wrapper.img_normal)
                
                if getattr(self, 'active_dropdown_close', None) == close_this_dropdown:
                    self.active_dropdown_close = None
                    if hasattr(self, 'main_mousewheel_func'):
                        self.canvas.bind_all("<MouseWheel>", self.main_mousewheel_func)
                        self.canvas.bind_all("<Button-4>", self.main_mousewheel_func)
                        self.canvas.bind_all("<Button-5>", self.main_mousewheel_func)

        def select_item(value):
            current_val.set(value)
            close_this_dropdown()

        for opt in options:
            btn = tk.Button(list_frame, text=opt, font=("Helvetica", 10), bg="#ffffff", fg="#333333",
                            relief="flat", anchor="w", padx=15, pady=8, cursor="hand2", activebackground="#f3f4f6")
            btn.pack(fill="x")
            btn.bind("<Button-1>", lambda e, v=opt: select_item(v))
            
            btn.bind("<MouseWheel>", _scroll_dropdown)
            btn.bind("<Button-4>", _scroll_dropdown)
            btn.bind("<Button-5>", _scroll_dropdown)

        list_frame.update_idletasks()
        list_canvas.configure(scrollregion=list_canvas.bbox("all"))

        def update_position():
            if not popup.winfo_ismapped(): return
            try:
                btn_x = wrapper.winfo_rootx()
                btn_y = wrapper.winfo_rooty()
                win_x = self.winfo_toplevel().winfo_rootx()
                win_y = self.winfo_toplevel().winfo_rooty()
                
                popup.place(x=btn_x - win_x, y=(btn_y - win_y) + 40, width=340)
                popup.lift()
            except Exception: pass
            popup.after(10, update_position)

        def toggle_popup(event):
            if popup.winfo_ismapped():
                close_this_dropdown()
            else:
                self.close_active_dropdown()
                self.active_dropdown_close = close_this_dropdown

                wrapper.itemconfig(rect_id, image=wrapper.img_active)
                
                btn_x = wrapper.winfo_rootx()
                btn_y = wrapper.winfo_rooty()
                win_x = self.winfo_toplevel().winfo_rootx()
                win_y = self.winfo_toplevel().winfo_rooty()
                
                popup.place(x=btn_x - win_x, y=(btn_y - win_y) + 40, width=340)
                popup.lift()
                
                popup.update_idletasks()
                list_canvas.configure(scrollregion=list_canvas.bbox("all"))
                
                update_position()
                
                self.canvas.unbind_all("<MouseWheel>")
                self.canvas.unbind_all("<Button-4>")
                self.canvas.unbind_all("<Button-5>")
                
                self.winfo_toplevel().bind_all("<MouseWheel>", _scroll_dropdown)
                self.winfo_toplevel().bind_all("<Button-4>", _scroll_dropdown)
                self.winfo_toplevel().bind_all("<Button-5>", _scroll_dropdown)

        for widget in [wrapper, display_lbl, arrow_lbl]:
            widget.bind("<Button-1>", toggle_popup)

        self.entries[label_text] = current_val
    
    def toggle_password(self, entry):
        entry.config(show="" if entry.cget("show") == "*" else "*")

    # ==========================================
    # REGISTRATION LOGIC
    # ==========================================
    def open_confirm_modal(self):
        import re
        
        if not all(e.get() and "Select" not in e.get() for e in self.entries.values()):
            messagebox.showerror("Error", "All fields are required")
            return
            
        if not self.terms_var.get():
            messagebox.showerror("Action Required", "You must agree to the Terms of Service and Privacy Policy to create an account.")
            return

        email = self.entries["Email"].get().strip()
        password = self.entries["Password"].get()
        confirm_password = self.entries["Confirm Password"].get()

        email_pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_pattern, email):
            messagebox.showerror("Invalid Email", "Please enter a valid email address containing '@' and a domain.")
            return

        password_pattern = r"^(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$"
        if not re.match(password_pattern, password):
            messagebox.showerror(
                "Weak Password", 
                "Password must contain:\n\n• At least 8 characters\n• 1 capital letter\n• 1 number\n• 1 special character"
            )
            return

        if password != confirm_password:
            messagebox.showerror("Error", "Passwords do not match")
            return
        
        details = {
            "User Type": self.entries["User Type"].get(),
            "Name": f"{self.entries['First Name'].get()} {self.entries['Last Name'].get()}",
            "Email": self.entries["Email"].get().strip(),
            "Blood Type": self.entries["Blood Type"].get(),
            "Barangay": self.entries["Barangay"].get()
        }
        self.show_confirmation_modal(details)

    def execute_registration(self):
        first_name = self.entries["First Name"].get()
        last_name = self.entries["Last Name"].get()
        email = self.entries["Email"].get().strip().lower()
        blood_type = self.entries["Blood Type"].get()
        barangay = self.entries["Barangay"].get()
        password = self.entries["Password"].get()
        user_type = self.entries["User Type"].get()

        is_donor = 1 if user_type == "Donor" else 0
        is_available = 1 if user_type == "Donor" else 0
        hashed_pw = generate_password_hash(password)

        conn = get_db_connection()
        if not conn: return
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                messagebox.showerror("Error", "Email already registered!")
                return

            cursor.execute("""
                INSERT INTO users 
                (first_name, last_name, email, blood_type, barangay, password, is_donor, is_available, is_verified) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0)
            """, (first_name, last_name, email, blood_type, barangay, hashed_pw, is_donor, is_available))

            conn.commit()
            
            messagebox.showinfo("Verification Required", "Account created!\n\nPlease check your email and click the verification link before logging in.")
            
            self.terms_var.set(False)
            for entry in self.entries.values():
                if isinstance(entry, tk.StringVar): 
                    entry.set(f"Select {list(self.entries.keys())[list(self.entries.values()).index(entry)]}")
                else: 
                    entry.delete(0, tk.END)
            self.check_password_strength() 
            
            self.controller.show_frame("LoginFrame")
            
        except Exception as e:
            messagebox.showerror("Database Error", str(e))
        finally:
            cursor.close()
            conn.close()
# ==========================================
# USER FRAMES
# ==========================================

class TermsOfServiceFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#ffffff")
        self.controller = controller

        # --- 1. CONTINUOUS SLIDESHOW BACKGROUND ---
        self.bg_label = tk.Label(self, bg="#1e293b")
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.image_paths = [
            "Pictures\Picture3.jpg",
            "Pictures\Picture2.jpg",
            "Pictures\Picture1.jpg",
            "Pictures\Laguna-Doctors-Hospital-768x512.webp"
        ]
        self.current_image_index = 0
        self.current_photo = None 

        self._resize_timer = None
        self.bind("<Configure>", self.on_resize)
        
        # Sync the image when opening the page for a seamless transition
        self.bind("<Map>", self.on_show)

        # --- 2. CENTER CONTENT CARD ---
        self.card = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=15, width=650, height=550)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)

        # Header
        header = tk.Frame(self.card, bg="#ffffff")
        header.pack(fill="x", padx=25, pady=25)
        
        tk.Label(header, text="Terms of Service", font=("Helvetica", 18, "bold"), bg="#ffffff", fg="#111827").pack(side="left")
        
        # Back Button
        close_btn = tk.Button(header, text="✕", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#ffffff", cursor="hand2", command=lambda: self.controller.show_frame("RegisterFrame"))
        close_btn.pack(side="right")

        # Scrollable Text Area
        content_frame = tk.Frame(self.card, bg="#f9fafb", highlightthickness=1, highlightbackground="#e5e5e5")
        content_frame.pack(fill="both", expand=True, padx=25, pady=(0, 25))
        
        self.text_widget = tk.Text(content_frame, font=("Helvetica", 10), bg="#f9fafb", fg="#333333", wrap="word", relief="flat", padx=20, pady=20)
        scrollbar = ttk.Scrollbar(content_frame, command=self.text_widget.yview)
        self.text_widget.configure(yscrollcommand=scrollbar.set)
        
        self.text_widget.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Insert Content
        self.text_widget.insert("1.0", self.get_content())
        self.text_widget.config(state="disabled")

        self.update_slideshow()

    def on_show(self, event):
        """Syncs the background to wherever the RegisterFrame left off"""
        try:
            reg_frame = self.controller.frames["RegisterFrame"]
            self.current_image_index = reg_frame.current_image_index
            self.show_current_image(self.winfo_width(), self.winfo_height())
        except KeyError:
            pass

    def on_resize(self, event):
        if event.widget == self:
            if self._resize_timer:
                self.after_cancel(self._resize_timer)
            self._resize_timer = self.after(200, lambda: self.show_current_image(event.width, event.height))

    def show_current_image(self, width, height):
        if width <= 1 or height <= 1 or not self.image_paths: return
        try:
            img_path = self.image_paths[self.current_image_index]
            if os.path.exists(img_path):
                img = Image.open(img_path)
                img_ratio = img.width / img.height
                screen_ratio = width / height
                
                if screen_ratio > img_ratio:
                    new_width = width
                    new_height = int(width / img_ratio)
                else:
                    new_height = height
                    new_width = int(height * img_ratio)
                    
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                left = (new_width - width) / 2
                top = (new_height - height) / 2
                right = (new_width + width) / 2
                bottom = (new_height + height) / 2
                img = img.crop((left, top, right, bottom))

                overlay = Image.new('RGBA', img.size, (0, 0, 0, 140)) 
                img = img.convert('RGBA')
                img = Image.alpha_composite(img, overlay)

                self.current_photo = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.current_photo)
        except Exception as e: print(f"Slideshow error: {e}")

    def update_slideshow(self):
        if self.winfo_ismapped() and self.image_paths:
            self.current_image_index = (self.current_image_index + 1) % len(self.image_paths)
            self.show_current_image(self.winfo_width(), self.winfo_height())
        self.after(5000, self.update_slideshow)

    def get_content(self):
        return """Important Medical Disclaimer:\nBloodifind is a technology platform designed to connect donors and recipients. We are not a medical institution. We do not test, screen, or collect blood. All medical procedures must be handled by certified medical professionals and hospitals.\n\n1. Acceptance of Terms\nBy accessing or using the Bloodifind web application, you agree to be bound by these Terms of Service. If you disagree with any part of the terms, you may not access the service.\n\n2. User Eligibility\nYou must be at least 18 years old to register as a donor independently. Users under 18 may use the service only with the involvement of a parent or guardian. By registering, you represent that the information you provide (including age and blood type) is accurate and truthful.\n\n3. User Responsibilities\n• Accuracy: You agree to provide accurate medical information regarding your blood type and health status. False information may endanger lives and will result in immediate account termination.\n• Safety: You agree to use the contact information provided by other users solely for the purpose of blood donation. Harassment, spamming, or misuse of data is strictly prohibited.\n• Commitment: If you agree to donate, please communicate effectively with the recipient. If you cannot make it, inform them immediately.\n\n4. Limitation of Liability\nBloodifind acts solely as a connector. We are not responsible for:\n• The medical suitability of any donor.\n• The outcome of any medical procedure or transfusion.\n• The conduct of any user, online or offline.\n• Any failure of a donor to attend a scheduled donation.\nAlways verify donor eligibility through official hospital screening processes before proceeding with any transfusion.\n\n5. Account Termination\nWe reserve the right to suspend or terminate your account at our sole discretion, without notice, for conduct that we believe violates these Terms or is harmful to other users of the Service, or for any other reason.\n\n6. Governing Law\nThese Terms shall be governed by and construed in accordance with the laws of the Philippines.\n\n7. Contact Us\nIf you have any questions about these Terms, please contact us at bloodifind.app@gmail.com."""


class PrivacyPolicyFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#ffffff")
        self.controller = controller

        # --- 1. CONTINUOUS SLIDESHOW BACKGROUND ---
        self.bg_label = tk.Label(self, bg="#1e293b")
        self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        self.image_paths = [
            "Pictures\Picture3.jpg",
            "Pictures\Picture2.jpg",
            "Pictures\Picture1.jpg",
            "Pictures\Laguna-Doctors-Hospital-768x512.webp"
        ]
        self.current_image_index = 0
        self.current_photo = None 

        self._resize_timer = None
        self.bind("<Configure>", self.on_resize)
        
        # Sync the image when opening the page for a seamless transition
        self.bind("<Map>", self.on_show)

        # --- 2. CENTER CONTENT CARD ---
        self.card = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=15, width=650, height=550)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)

        # Header
        header = tk.Frame(self.card, bg="#ffffff")
        header.pack(fill="x", padx=25, pady=25)
        
        tk.Label(header, text="Privacy Policy", font=("Helvetica", 18, "bold"), bg="#ffffff", fg="#111827").pack(side="left")
        
        # Back Button
        close_btn = tk.Button(header, text="✕", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#ffffff", cursor="hand2", command=lambda: self.controller.show_frame("RegisterFrame"))
        close_btn.pack(side="right")

        # Scrollable Text Area
        content_frame = tk.Frame(self.card, bg="#f9fafb", highlightthickness=1, highlightbackground="#e5e5e5")
        content_frame.pack(fill="both", expand=True, padx=25, pady=(0, 25))
        
        self.text_widget = tk.Text(content_frame, font=("Helvetica", 10), bg="#f9fafb", fg="#333333", wrap="word", relief="flat", padx=20, pady=20)
        scrollbar = ttk.Scrollbar(content_frame, command=self.text_widget.yview)
        self.text_widget.configure(yscrollcommand=scrollbar.set)
        
        self.text_widget.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Insert Content
        self.text_widget.insert("1.0", self.get_content())
        self.text_widget.config(state="disabled")

        self.update_slideshow()

    def on_show(self, event):
        """Syncs the background to wherever the RegisterFrame left off"""
        try:
            reg_frame = self.controller.frames["RegisterFrame"]
            self.current_image_index = reg_frame.current_image_index
            self.show_current_image(self.winfo_width(), self.winfo_height())
        except KeyError:
            pass

    def on_resize(self, event):
        if event.widget == self:
            if self._resize_timer:
                self.after_cancel(self._resize_timer)
            self._resize_timer = self.after(200, lambda: self.show_current_image(event.width, event.height))

    def show_current_image(self, width, height):
        if width <= 1 or height <= 1 or not self.image_paths: return
        try:
            img_path = self.image_paths[self.current_image_index]
            if os.path.exists(img_path):
                img = Image.open(img_path)
                img_ratio = img.width / img.height
                screen_ratio = width / height
                
                if screen_ratio > img_ratio:
                    new_width = width
                    new_height = int(width / img_ratio)
                else:
                    new_height = height
                    new_width = int(height * img_ratio)
                    
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                left = (new_width - width) / 2
                top = (new_height - height) / 2
                right = (new_width + width) / 2
                bottom = (new_height + height) / 2
                img = img.crop((left, top, right, bottom))

                overlay = Image.new('RGBA', img.size, (0, 0, 0, 140)) 
                img = img.convert('RGBA')
                img = Image.alpha_composite(img, overlay)

                self.current_photo = ImageTk.PhotoImage(img)
                self.bg_label.config(image=self.current_photo)
        except Exception as e: print(f"Slideshow error: {e}")

    def update_slideshow(self):
        if self.winfo_ismapped() and self.image_paths:
            self.current_image_index = (self.current_image_index + 1) % len(self.image_paths)
            self.show_current_image(self.winfo_width(), self.winfo_height())
        self.after(5000, self.update_slideshow)

    def get_content(self):
        return """Privacy Policy\nLast Updated: November 2025\n\nWelcome to Bloodifind. We respect your privacy and are committed to protecting your personal data. This Privacy Policy explains how we collect, use, and safeguard your information when you use our web application.\n\n1. Information We Collect\nTo facilitate blood donation connections, we collect the following types of information:\n• Personal Identity Information: Name, age, and gender.\n• Contact Information: Email address (bloodifind.app@gmail.com), phone numbers, and social media handles (if provided).\n• Health Information: Blood type (A, B, AB, O) and Rh factor.\n• Location Data: Your city, municipality, or specific geolocation coordinates. This is used to display your rough location on our interactive map to help nearby users find you.\n\n2. How We Use Your Information\nWe use the collected data for the following purposes:\n• To register you as a Donor or Recipient in our system.\n• To visualize donor availability on the Bloodifind Map.\n• To enable communication between potential donors and recipients.\n• To verify accounts and prevent fraud.\n\n3. Data Sharing and Visibility\nPublic Visibility: By default, limited information (Blood Type, City/Location, and First Name) may be visible to other registered users on the map to facilitate finding a match.\nPrivate Contact Info: Your specific contact details (Phone Number/Email) are only shared when you explicitly agree to connect with another user or strictly for the purpose of emergency blood donation coordination.\nWe do not sell, trade, or rent your personal identification information to others.\n\n4. Data Security\nWe implement appropriate technical and organizational security measures to protect your data against unauthorized access, alteration, disclosure, or destruction. However, no method of transmission over the Internet is 100% secure, and we cannot guarantee absolute security.\n\n5. Your Rights\nYou have the right to access, update, or delete your account information at any time via your Dashboard settings. If you wish to remove your data completely from our system, please contact support.\n\n6. Changes to This Policy\nWe may update our Privacy Policy from time to time. We will notify you of any changes by posting the new Privacy Policy on this page.\n\nContact Us\nIf you have any questions about this Privacy Policy, please contact us:\nEmail: bloodifind.app@gmail.com"""



class DashboardFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        # Store image references so Python's garbage collector doesn't delete them
        self.card_images = [] 
        
        # --- PAGINATION TRACKERS ---
        self.current_page = 1
        self.cards_per_page = 12

        # --- HEADER ---
        header = tk.Frame(self, bg="#ffffff", height=70, highlightbackground="#e5e5e5", highlightthickness=1)
        header.pack(fill="x")
        
        self.logo_img = None
        try:
            if os.path.exists(LOGO_FILE):
                img = Image.open(LOGO_FILE).resize((40, 40), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(header, image=self.logo_img, bg="#ffffff").pack(side="left", padx=(30, 10), pady=15)
        except: pass
            
        tk.Label(header, text="BloodiFind", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#b91c1c").pack(side="left", pady=15)

        nav_frame = tk.Frame(header, bg="#ffffff")
        nav_frame.pack(side="right", padx=30, pady=15)
        
        # Notice: Availability has been removed from here
        self.create_nav_link(nav_frame, "Logout", self.on_logout)
        self.create_nav_link(nav_frame, "Profile", lambda: controller.show_frame("ProfileFrame"))
        self.create_nav_link(nav_frame, "Messages", lambda: controller.show_frame("ChatRequestsFrame"))
        self.create_nav_link(nav_frame, "Switch Role", self.switch_role)
        self.create_nav_link(nav_frame, "Map View", lambda: controller.show_frame("DashboardMapFrame"))

        # --- MAIN CANVAS ---
        self.canvas = tk.Canvas(self, highlightthickness=0, bg="#f4f5f7")
        self.canvas.pack(fill="both", expand=True)

        self.scrollbar = RoundedScrollbar(self, command=self.custom_yview)
        self.scrollbar.place(relx=1.0, rely=0.0, relheight=1.0, anchor="ne", x=-5, y=20, height=-40)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        # --- BACKGROUND IMAGE ---
        hands_bg_path = os.path.join(BASE_PATH, "Pictures", "hands.png")
        if not os.path.exists(hands_bg_path):
            hands_bg_path = os.path.join(BASE_PATH, "Pictures", "hands.jpg")
            
        try:
            if os.path.exists(hands_bg_path):
                self.original_bg_image = Image.open(hands_bg_path)
            else:
                self.original_bg_image = None
        except Exception:
            self.original_bg_image = None

        self.bg_image_id = self.canvas.create_image(0, 0, anchor="nw")

        # --- UI TEXT ELEMENTS ---
        self.welcome_text_id = self.canvas.create_text(40, 40, text="Welcome, User!", font=("Helvetica", 22, "bold"), fill="#b91c1c", anchor="nw")
        self.subtitle_text_id = self.canvas.create_text(40, 75, text="Emergency blood donations made simple", font=("Helvetica", 11), fill="#555555", anchor="nw")

        # --- SEARCH BAR ---
        self.search_canvas = tk.Canvas(self.canvas, height=42, bg="#f4f5f7", highlightthickness=0)
        self.search_window_id = self.canvas.create_window(40, 110, window=self.search_canvas, anchor="nw", width=800)

        self.search_entry = tk.Entry(self.search_canvas, bd=0, highlightthickness=0, bg="#ffffff", font=("Helvetica", 11), fg="#666666")
        self.search_entry.insert(0, "Search by Name, Location, or Blood Type")
        
        self.search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self.search_entry.bind("<FocusOut>", self._on_search_focus_out)
        self.search_entry.bind("<KeyRelease>", lambda e: self.load_donors()) 
        self.search_canvas.bind("<Configure>", self._draw_search_bar)

        self.canvas.bind("<Configure>", self._on_canvas_resize)

        def _on_mousewheel(event):
            if getattr(event, 'delta', 0) != 0:
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                if getattr(event, 'num', None) == 4:
                    self.canvas.yview_scroll(-1, "units")
                elif getattr(event, 'num', None) == 5:
                    self.canvas.yview_scroll(1, "units")
            self.sync_background()

        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", _on_mousewheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    def custom_yview(self, *args):
        self.canvas.yview(*args)
        self.sync_background()

    def sync_background(self):
        top_y = self.canvas.canvasy(0)
        self.canvas.coords(self.bg_image_id, 0, top_y)

    def _on_canvas_resize(self, event):
        if self.original_bg_image:
            width = event.width
            height = event.height
            if width > 1 and height > 1:
                resized_img = self.original_bg_image.resize((width, height), Image.Resampling.LANCZOS)
                self.dashboard_bg_img = ImageTk.PhotoImage(resized_img)
                self.canvas.itemconfig(self.bg_image_id, image=self.dashboard_bg_img)
                self.sync_background()
                
        new_width = event.width - 80
        if new_width > 0:
            self.canvas.itemconfig(self.search_window_id, width=new_width)

        if hasattr(self, '_resize_timer') and self._resize_timer:
            self.after_cancel(self._resize_timer)
        self._resize_timer = self.after(200, self.load_donors)

    def _draw_search_bar(self, event):
        w = event.width
        self.search_canvas.delete("all")
        self.search_bg = self.draw_rounded_rect(self.search_canvas, 2, 2, w-2, 40, radius=12, fill="#ffffff", outline="#cccccc")
        self.search_canvas.create_text(25, 21, text="🔍", fill="#999999", font=("Helvetica", 12))
        self.search_canvas.create_window(45, 21, window=self.search_entry, width=w-60, anchor="w")

    def _on_search_focus_in(self, e):
        if self.search_entry.get() == "Search by Name, Location, or Blood Type":
            self.search_entry.delete(0, tk.END)
            self.search_entry.config(fg="#000000")

    def _on_search_focus_out(self, e):
        if not self.search_entry.get():
            self.search_entry.insert(0, "Search by Name, Location, or Blood Type")
            self.search_entry.config(fg="#666666")

    def draw_rounded_rect(self, canvas, x1, y1, x2, y2, radius=25, **kwargs):
        points = [x1+radius, y1, x1+radius, y1, x2-radius, y1, x2-radius, y1, 
                  x2, y1, x2, y1+radius, x2, y1+radius, x2, y2-radius, 
                  x2, y2-radius, x2, y2, x2-radius, y2, x2-radius, y2, 
                  x1+radius, y2, x1+radius, y2, x1, y2, x1, y2-radius, 
                  x1, y2-radius, x1, y1+radius, x1, y1+radius, x1, y1]
        return canvas.create_polygon(points, **kwargs, smooth=True)

    def get_blood_color(self, blood_type):
        colors = {
            "A+": "#f97316", "O+": "#ef4444", "O-": "#b91c1c",
            "AB-": "#b45309", "B+": "#fbd38d", "B-": "#d97706",
            "AB+": "#fcd34d", "A-": "#ea580c"
        }
        return colors.get(blood_type, "#ef4444")

    def create_smooth_badge(self, width, height, radius, hex_color):
        scale = 4 
        big_w, big_h = width * scale, height * scale
        img = Image.new("RGBA", (big_w, big_h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, big_w - 1, big_h - 1), radius=radius*scale, fill=hex_color)
        img = img.resize((width, height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def create_nav_link(self, parent, text, command):
        # Includes the CTkButton rounded UI upgrade from your previous request
        btn = ctk.CTkButton(
            parent, 
            text=text, 
            font=("Helvetica", 11, "bold"),
            fg_color="#ffffff",
            text_color="#4b5563",
            hover_color="#f3f4f6",
            corner_radius=16,
            border_width=1,
            border_color="#e5e7eb",
            width=0,
            height=32,
            cursor="hand2",
            command=command
        )
        btn.pack(side="right", padx=6)

    def load_donors(self, reset_page=False):
        import math
        
        if self.controller.current_user_name:
            self.canvas.itemconfig(self.welcome_text_id, text=f"Welcome, {self.controller.current_user_name.title()}!")

        # Wipe old cards and images to prevent visual bugs and memory leaks
        self.canvas.delete("all_cards")
        self.canvas.delete("pagination")
        self.card_images.clear()

        search_term = ""
        if hasattr(self, 'search_entry'):
            raw_term = self.search_entry.get().strip().lower()
            if raw_term and raw_term != "search by name, location, or blood type":
                search_term = raw_term
                if reset_page or not hasattr(self, '_last_search_term') or self._last_search_term != search_term:
                    self.current_page = 1
                self._last_search_term = search_term

        conn = get_db_connection()
        if not conn: return
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, first_name, last_name, blood_type, barangay, is_donor, is_available 
            FROM users 
            WHERE is_admin = 0 AND is_archived = 0 AND is_verified = 1 AND id != %s 
            ORDER BY is_available DESC, is_donor DESC
        """, (self.controller.current_user_id,))
        users = cursor.fetchall()
        cursor.close()
        conn.close()

        canvas_width = self.canvas.winfo_width()
        if canvas_width < 100: canvas_width = 1000

        card_w, card_h = 350, 150
        padding_x, padding_y = 25, 25
        start_y = 180

        available_width = canvas_width - 80 
        columns = max(1, available_width // (card_w + padding_x))

        filtered_users = []
        for u in users:
            searchable_text = f"{u['first_name']} {u['last_name']} {u['blood_type']} {u['barangay']}".lower()
            if search_term and search_term not in searchable_text: continue
            filtered_users.append(u)

        # --- Pagination Logic ---
        total_items = len(filtered_users)
        total_pages = max(1, math.ceil(total_items / self.cards_per_page))
        
        if self.current_page > total_pages:
            self.current_page = total_pages
            
        start_idx = (self.current_page - 1) * self.cards_per_page
        end_idx = start_idx + self.cards_per_page
        paginated_users = filtered_users[start_idx:end_idx]

        actual_columns = min(len(paginated_users), columns) if paginated_users else 1
        total_grid_width = (actual_columns * card_w) + ((actual_columns - 1) * padding_x)
        start_x = max(40, (canvas_width - total_grid_width) // 2)

        display_index = 0
        for u in paginated_users:
            name = f"{u['first_name']}".title()
            role = "Donor" if u['is_donor'] == 1 else "Recipient"
            
            row = display_index // columns
            col = display_index % columns
            
            x = start_x + col * (card_w + padding_x)
            y = start_y + row * (card_h + padding_y)
            
            tag = f"card_{u['id']}"
            shared_tags = (tag, "all_cards") 
            
            # 0. Shadow Layers 
            self.draw_rounded_rect(self.canvas, x+8, y+8, x+352, y+152, radius=12, fill="#d1d5db", outline="", tags=shared_tags)
            self.draw_rounded_rect(self.canvas, x+7, y+7, x+349, y+149, radius=12, fill="#e5e7eb", outline="", tags=shared_tags)

            # 1. Main Background
            bg_id = self.draw_rounded_rect(self.canvas, x+5, y+5, x+345, y+145, radius=12, fill="#ffffff", outline="#E2E2E2", width=1, tags=shared_tags)
            
            # 2. Blood Type Badge
            badge_color = self.get_blood_color(u['blood_type'])
            badge_img = self.create_smooth_badge(46, 36, 14, badge_color)
            self.card_images.append(badge_img) 
            self.canvas.create_image(x+40, y+35, image=badge_img, anchor="center", tags=shared_tags)
            self.canvas.create_text(x+40, y+35, text=u['blood_type'], fill="#ffffff", font=("Helvetica", 11, "bold"), tags=shared_tags)
            
            # 3. Dynamic Pills
            status_text = "● Available" if u['is_available'] else "● Unavailable"
            status_bg = "#dcfce7" if u['is_available'] else "#f3f4f6"
            status_fg = "#166534" if u['is_available'] else "#9ca3af"
            pill_width = 85
            self.draw_rounded_rect(self.canvas, x+335 - pill_width, y+18, x+335, y+42, radius=12, fill=status_bg, outline="", tags=shared_tags)
            self.canvas.create_text(x+335 - (pill_width/2), y+30, text=status_text, fill=status_fg, font=("Helvetica", 8, "bold"), tags=shared_tags)
            
            role_bg = "#ffe4e6" if role == "Donor" else "#e0f2fe"
            role_fg = "#ef4444" if role == "Donor" else "#3b82f6"
            role_width = 75
            offset_x = x + 335 - pill_width - 8
            self.draw_rounded_rect(self.canvas, offset_x - role_width, y+18, offset_x, y+42, radius=12, fill=role_bg, outline="", tags=shared_tags)
            self.canvas.create_text(offset_x - (role_width/2), y+30, text=f"● {role}", fill=role_fg, font=("Helvetica", 8, "bold"), tags=shared_tags)
            
            # 4. Text Info
            self.canvas.create_text(x+20, y+75, text="👤", fill="#6b7280", font=("Helvetica", 11), anchor="w", tags=shared_tags)
            self.canvas.create_text(x+42, y+75, text=name, fill="#374151", font=("Helvetica", 12, "bold"), anchor="w", tags=shared_tags)
            self.canvas.create_text(x+20, y+105, text="📍", fill="#9ca3af", font=("Helvetica", 11), anchor="w", tags=shared_tags)
            self.canvas.create_text(x+42, y+105, text=f"{u['barangay']}, Santa Cruz", fill="#6b7280", font=("Helvetica", 10), anchor="w", tags=shared_tags)

            # 5. Button
            btn_w = 110
            btn_id = self.draw_rounded_rect(self.canvas, x+335 - btn_w, y+85, x+335, y+120, radius=17, fill="#ef4444", outline="", tags=shared_tags)
            self.canvas.create_text(x+335 - (btn_w/2), y+102.5, text="👁 View Profile", fill="#ffffff", font=("Helvetica", 9, "bold"), tags=shared_tags)

            # 6. Interaction Bindings
            def bind_events(current_tag, bg, btn, uid, uname, ubtype, ubrgy):
                def on_enter(e):
                    self.canvas.itemconfig(bg, fill="#fde7e7")
                    self.canvas.itemconfig(btn, fill="#dc2626")
                    self.canvas.config(cursor="hand2")
                def on_leave(e):
                    self.canvas.itemconfig(bg, fill="#ffffff")
                    self.canvas.itemconfig(btn, fill="#ef4444")
                    self.canvas.config(cursor="")
                def on_click(e):
                    self.open_user_modal(uid, uname, ubtype, ubrgy)

                self.canvas.tag_bind(current_tag, "<Enter>", on_enter)
                self.canvas.tag_bind(current_tag, "<Leave>", on_leave)
                self.canvas.tag_bind(current_tag, "<Button-1>", on_click)

            bind_events(tag, bg_id, btn_id, u['id'], name, u['blood_type'], u['barangay'])
            display_index += 1

        # Calculate max_y based on the rows drawn
        total_rows_drawn = ((display_index - 1) // columns + 1) if display_index > 0 else 0
        grid_bottom_y = start_y + (total_rows_drawn * (card_h + padding_y))

        # --- Interactive Pagination UI ---
        if total_pages > 0:
            pag_y = grid_bottom_y + 30 
            center_x = canvas_width // 2

            # Previous Button
            prev_color = "#374151" if self.current_page > 1 else "#d1d5db"
            prev_bg = self.draw_rounded_rect(self.canvas, center_x - 120, pag_y, center_x - 40, pag_y + 36, radius=18, fill="#ffffff", outline="#e5e7eb", tags="pagination")
            prev_txt = self.canvas.create_text(center_x - 80, pag_y + 18, text="← Prev", fill=prev_color, font=("Helvetica", 10, "bold"), tags="pagination")

            # Page Indicator
            self.canvas.create_text(center_x, pag_y + 18, text=f"{self.current_page} of {total_pages}", fill="#6b7280", font=("Helvetica", 11), tags="pagination")

            # Next Button
            next_color = "#374151" if self.current_page < total_pages else "#d1d5db"
            next_bg = self.draw_rounded_rect(self.canvas, center_x + 40, pag_y, center_x + 120, pag_y + 36, radius=18, fill="#ffffff", outline="#e5e7eb", tags="pagination")
            next_txt = self.canvas.create_text(center_x + 80, pag_y + 18, text="Next →", fill=next_color, font=("Helvetica", 10, "bold"), tags="pagination")

            # Pagination Interactions
            def change_page(direction):
                if direction == -1 and self.current_page > 1:
                    self.current_page -= 1
                    self.load_donors()
                    self.canvas.yview_moveto(0)
                elif direction == 1 and self.current_page < total_pages:
                    self.current_page += 1
                    self.load_donors()
                    self.canvas.yview_moveto(0)

            if self.current_page > 1:
                self.canvas.tag_bind(prev_bg, "<Button-1>", lambda e: change_page(-1))
                self.canvas.tag_bind(prev_txt, "<Button-1>", lambda e: change_page(-1))
                self.canvas.tag_bind(prev_bg, "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
                self.canvas.tag_bind(prev_bg, "<Leave>", lambda e: self.canvas.config(cursor=""))

            if self.current_page < total_pages:
                self.canvas.tag_bind(next_bg, "<Button-1>", lambda e: change_page(1))
                self.canvas.tag_bind(next_txt, "<Button-1>", lambda e: change_page(1))
                self.canvas.tag_bind(next_bg, "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
                self.canvas.tag_bind(next_bg, "<Leave>", lambda e: self.canvas.config(cursor=""))

            max_y = pag_y + 80
        else:
            max_y = grid_bottom_y + 40

        if max_y < self.canvas.winfo_height(): 
            max_y = self.canvas.winfo_height()

        self.canvas.configure(scrollregion=(0, 0, canvas_width, max_y))

    def switch_role(self):
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT is_donor FROM users WHERE id = %s", (self.controller.current_user_id,))
        is_donor = cursor.fetchone()['is_donor']
        
        new_role = 0 if is_donor == 1 else 1
        new_avail = 0 if new_role == 0 else 1
        
        cursor.execute("UPDATE users SET is_donor = %s, is_available = %s WHERE id = %s", (new_role, new_avail, self.controller.current_user_id))
        conn.commit()
        conn.close()
        
        role_text = "Donor" if new_role == 1 else "Recipient"
        messagebox.showinfo("Role Updated", f"You have switched your role to {role_text}.")
        self.load_donors() 

    def on_logout(self):
        # 1. Trigger the confirmation pop-up
        confirm = messagebox.askyesno(
            "Confirm Logout", 
            "Are you sure you want to log out?",
            icon='warning' 
        )
        
        # 2. Check the user's response
        if confirm:
            # Clear the session variables
            self.controller.current_user_id = None
            self.controller.current_user_name = None
            self.controller.is_admin = 0
            
            # Switch back to the login screen
            self.controller.show_frame("LoginFrame")
        else:
            # If they click "No/Cancel", do nothing and just return
            return

    def open_user_modal(self, user_id, name, blood_type, barangay):
        if hasattr(self, 'active_overlay') and self.active_overlay.winfo_exists():
            return 
            
        root = self.winfo_toplevel()
        root.update() 
        
        overlay = tk.Toplevel(root)
        self.active_overlay = overlay 
        
        overlay.configure(bg="black")
        overlay.attributes('-alpha', 0.5)
        overlay.overrideredirect(True)
        
        modal = tk.Toplevel(overlay)
        modal.overrideredirect(True)
        
        transparent_color = "#000001" 
        modal.configure(bg=transparent_color)
        
        try:
            modal.wm_attributes("-transparentcolor", transparent_color)
        except Exception: pass 

        modal_w, modal_h = 400, 380

        bg_canvas = tk.Canvas(modal, width=modal_w, height=modal_h, bg=transparent_color, highlightthickness=0)
        bg_canvas.pack(fill="both", expand=True)

        def create_smooth_bg(w, h, r):
            scale = 4
            img = Image.new("RGBA", (w * scale, h * scale), (255, 255, 255, 0))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle((0, 0, (w * scale) - 1, (h * scale) - 1), radius=r * scale, fill="#ffffff", outline="#cccccc", width=1 * scale)
            return ImageTk.PhotoImage(img.resize((w, h), Image.Resampling.LANCZOS))

        modal.bg_img = create_smooth_bg(modal_w, modal_h, 20)
        bg_canvas.create_image(0, 0, image=modal.bg_img, anchor="nw")

        def apply_centering():
            if not overlay.winfo_exists(): return
            
            app_w, app_h = root.winfo_width(), root.winfo_height()
            app_x, app_y = root.winfo_rootx(), root.winfo_rooty()
            
            overlay.geometry(f"{app_w}x{app_h}+{app_x}+{app_y}")
            
            m_x = app_x + (app_w // 2) - (modal_w // 2)
            m_y = app_y + (app_h // 2) - (modal_h // 2)
            modal.geometry(f"{modal_w}x{modal_h}+{m_x}+{m_y}")

        apply_centering()

        def sync_windows(e=None):
            if e and e.widget != root: return
            apply_centering()
        
        sync_id = root.bind("<Configure>", sync_windows, add="+")

        def close_modal():
            modal.grab_release()
            root.unbind("<Configure>", sync_id)
            overlay.destroy()

        inner = tk.Frame(bg_canvas, bg="#ffffff")
        bg_canvas.create_window(modal_w//2, modal_h//2, window=inner, width=modal_w-20, height=modal_h-20)

        header_frame = tk.Frame(inner, bg="#ffffff")
        header_frame.pack(fill="x", padx=15, pady=(15, 10))
        
        tk.Label(header_frame, text="User Details", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#333333").pack(side="left")
        close_btn = tk.Button(header_frame, text="✕", font=("Helvetica", 12), bg="#ffffff", fg="#666666", bd=0, activebackground="#f3f4f6", cursor="hand2", command=close_modal)
        close_btn.pack(side="right")

        info_frame = tk.Frame(inner, bg="#ffffff")
        info_frame.pack(fill="x", padx=15, pady=5)
        
        def create_info_row(label_text, value_text):
            row = tk.Frame(info_frame, bg="#ffffff")
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label_text, font=("Helvetica", 10, "bold"), fg="#b91c1c", bg="#ffffff").pack(side="left")
            tk.Label(row, text=value_text, font=("Helvetica", 10), fg="#333333", bg="#ffffff").pack(side="left")
            
        create_info_row("Name: ", name)
        create_info_row("ID: ", f"#{user_id}")
        create_info_row("Blood Type: ", blood_type)
        create_info_row("Location: ", f"{barangay}, Santa Cruz")

        text_frame = tk.Frame(inner, bg="#ffffff", highlightthickness=1, highlightbackground="#e5e5e5", bd=0)
        text_frame.pack(fill="both", expand=True, padx=15, pady=(15, 15))
        
        msg_box = tk.Text(text_frame, font=("Helvetica", 10), fg="#999999", relief="flat", padx=10, pady=10, height=5)
        msg_box.pack(fill="both", expand=True)
        msg_box.insert("1.0", "Type your message here...")
        
        def on_focus_in(e):
            if msg_box.get("1.0", "end-1c") == "Type your message here...":
                msg_box.delete("1.0", "end")
                msg_box.config(fg="#333333")
                
        def on_focus_out(e):
            if not msg_box.get("1.0", "end-1c").strip():
                msg_box.insert("1.0", "Type your message here...")
                msg_box.config(fg="#999999")
                
        msg_box.bind("<FocusIn>", on_focus_in)
        msg_box.bind("<FocusOut>", on_focus_out)

        btn_frame = tk.Frame(inner, bg="#ffffff")
        btn_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        def send_message():
                content = msg_box.get("1.0", "end-1c").strip()
                if not content or content == "Type your message here...":
                    messagebox.showwarning("Empty Message", "Please type a message first.", parent=modal)
                    return
                    
                try:
                    from db_helper import get_db_connection
                    conn = get_db_connection()
                    cursor = conn.cursor(dictionary=True)
                    current_user = self.controller.current_user_id
                    
                    cursor.execute("""
                        SELECT id FROM chat_requests 
                        WHERE (requester_id = %s AND donor_id = %s) 
                           OR (requester_id = %s AND donor_id = %s)
                    """, (current_user, user_id, user_id, current_user))
                    
                    existing_request = cursor.fetchall()
                    
                    if not existing_request:
                        cursor.execute("INSERT INTO chat_requests (requester_id, donor_id, status) VALUES (%s, %s, 'pending')", (current_user, user_id))
                    
                    cursor.execute("""
                        INSERT INTO messages (sender_id, receiver_id, message, is_read) 
                        VALUES (%s, %s, %s, 0)
                    """, (current_user, user_id, content))
                    
                    conn.commit()
                    conn.close()
                    
                    close_modal()
                    messagebox.showinfo("Success", f"Message sent to {name}!", parent=root)
                    self.controller.show_frame("ChatRequestsFrame")
                    
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to send message: {e}", parent=modal)

        send_btn = ctk.CTkButton(btn_frame, text="Send Message", font=("Helvetica", 11, "bold"), 
                                fg_color="#e10000", hover_color="#cc0000", text_color="#ffffff", 
                                corner_radius=8, height=35, command=send_message)
        send_btn.pack(side="left")

        def final_show():
            overlay.lift()
            modal.lift()
            modal.focus_force()
            modal.grab_set()
            
        root.after(10, final_show)


class ProfileFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#ffffff")
        self.controller = controller
        self.info_vars = {}
        self.sidebar_btns = {} # Track sidebar buttons for active states

        # ==========================================
        # 1. HEADER
        # ==========================================
        header = tk.Frame(self, bg="#ffffff", height=70, highlightbackground="#e5e5e5", highlightthickness=1)
        header.pack(fill="x")
        
        self.logo_img = None
        try:
            if os.path.exists(LOGO_FILE):
                img = Image.open(LOGO_FILE).resize((40, 40), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(header, image=self.logo_img, bg="#ffffff").pack(side="left", padx=(30, 10), pady=15)
        except: 
            pass
            
        tk.Label(header, text="BloodiFind", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#b91c1c").pack(side="left", pady=15)

        nav_frame = tk.Frame(header, bg="#ffffff")
        nav_frame.pack(side="right", padx=30, pady=15)
        
        back_btn = ctk.CTkButton(
            nav_frame,
            text="←", 
            font=("Helvetica", 20, "bold"),
            width=38,
            height=38,
            corner_radius=19,
            fg_color="#f3f4f6",
            text_color="#111827",
            hover_color="#e5e7eb",
            cursor="hand2",
            command=lambda: controller.show_frame("DashboardFrame") 
        )
        back_btn.pack(side="right", padx=10)
        
        # ==========================================
        # 2. MAIN SPLIT-PANE LAYOUT
        # ==========================================
        main_body = tk.Frame(self, bg="#ffffff")
        main_body.pack(fill="both", expand=True)

        # --- LEFT SIDEBAR ---
        self.sidebar = tk.Frame(main_body, bg="#ffffff", width=280, highlightthickness=1, highlightbackground="#f0f0f0")
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Label(self.sidebar, text="Profile", font=("Helvetica", 18, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w", padx=30, pady=(40, 20))

        # --- MODERNIZED SIDEBAR BUTTONS ---
        self.create_sidebar_btn("account", "⚙", "Account Setting", self.show_account_settings)
        self.create_sidebar_btn("about", "ℹ", "About Us", self.show_about_us)

        # --- RIGHT CONTENT PANEL ---
        self.content_panel = tk.Frame(main_body, bg="#ffffff")
        self.content_panel.pack(side="left", fill="both", expand=True)

        # Create the switchable sub-frames
        # Create the switchable sub-frames
        self.account_frame = tk.Frame(self.content_panel, bg="#ffffff") # <-- Removed padx/pady here
        self.about_frame = tk.Frame(self.content_panel, bg="#ffffff") 

        # Build the interfaces
        self.build_account_settings_ui()
        self.build_about_us_ui()

        # Show default view
        self.show_account_settings()

    # ==========================================
    # VIEW SWITCHING LOGIC
    # ==========================================

    def show_account_settings(self):
        self.set_active_sidebar("account")
        self.about_frame.pack_forget()
        self.account_frame.pack(fill="both", expand=True)

    def show_about_us(self):
        self.set_active_sidebar("about")
        self.account_frame.pack_forget()
        self.about_frame.pack(fill="both", expand=True)

    def set_active_sidebar(self, active_id):
        """Updates the styling of the sidebar buttons to show the active page."""
        for id_name, elements in self.sidebar_btns.items():
            if id_name == active_id:
                elements["frame"].config(bg="#f3f4f6")
                elements["icon"].config(fg="#b91c1c", bg="#f3f4f6") 
                elements["text"].config(font=("Helvetica", 10, "bold"), fg="#111827", bg="#f3f4f6")
            else:
                elements["frame"].config(bg="#ffffff")
                elements["icon"].config(fg="#9ca3af", bg="#ffffff")
                elements["text"].config(font=("Helvetica", 10, "normal"), fg="#6b7280", bg="#ffffff")

    # ==========================================
    # UI BUILDERS
    # ==========================================

    def build_account_settings_ui(self):
        # --- 1. SETUP CANVAS & SCROLLBAR ---
        canvas = tk.Canvas(self.account_frame, bg="#ffffff", highlightthickness=0)
        scrollbar = RoundedScrollbar(self.account_frame, command=canvas.yview)
        
        scroll_content = tk.Frame(canvas, bg="#ffffff")
        canvas_window = canvas.create_window((0, 0), window=scroll_content, anchor="nw")
        
        def resize_canvas(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(canvas_window, width=canvas.winfo_width())

        scroll_content.bind("<Configure>", resize_canvas)
        canvas.bind("<Configure>", resize_canvas)
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(2, 5), pady=20)

        # Content Container (Re-applying the padding we removed from __init__)
        main_container = tk.Frame(scroll_content, bg="#ffffff")
        main_container.pack(fill="both", expand=True, padx=50, pady=40)

        # --- 2. BUILD ACCOUNT CONTENT ---
        tk.Label(main_container, text="Account Setting", font=("Helvetica", 22, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w")
        tk.Frame(main_container, height=1, bg="#e5e5e5").pack(fill="x", pady=(10, 30))

        # Section 1: Personal Details
        tk.Label(main_container, text="Personal Details", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w")
        
        info_card = tk.Frame(main_container, bg="#ffffff", highlightthickness=1, highlightbackground="#f3f4f6", padx=30, pady=30)
        info_card.pack(fill="x", pady=(15, 30))

        edit_btn = tk.Button(info_card, text="Edit", bg="#1f2937", fg="white", font=("Helvetica", 9, "bold"), 
                             padx=15, pady=5, bd=0, cursor="hand2", command=self.toggle_edit)
        edit_btn.place(relx=1.0, rely=0.0, anchor="ne")

        self.create_detail_row(info_card, "First Name", "Loading...")
        self.create_detail_row(info_card, "Last Name", "Loading...")
        self.create_detail_row(info_card, "Email", "Loading...", reveal=True)
        self.create_detail_row(info_card, "Blood Type", "Loading...")
        self.create_detail_row(info_card, "Barangay", "Loading...")
        
        # Section 2: Availability 
        tk.Label(main_container, text="Availability", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w")
        tk.Label(main_container, text="Toggle your visibility on the map to other users.", font=("Helvetica", 10), bg="#ffffff", fg="#6b7280").pack(anchor="w", pady=(2, 10))
        
        self.avail_switch = ctk.CTkSwitch(main_container, text="Loading...", font=("Helvetica", 11, "bold"), text_color="#111827", progress_color="#22c55e", command=self.toggle_availability)
        self.avail_switch.pack(anchor="w", pady=(0, 20))

        tk.Frame(main_container, height=1, bg="#f3f4f6").pack(fill="x", pady=10)

        # Section 3: Password Management
        tk.Label(main_container, text="Password", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w")
        tk.Label(main_container, text="Manage your password settings.", font=("Helvetica", 10), bg="#ffffff", fg="#6b7280").pack(anchor="w", pady=(2, 10))
        
        pw_btn = tk.Button(main_container, text="Change Password", bg="#22c55e", fg="white", font=("Helvetica", 10, "bold"), 
                           padx=20, pady=8, bd=0, cursor="hand2", command=self.change_password_modal)
        pw_btn.pack(anchor="w", pady=(0, 30))

        tk.Frame(main_container, height=1, bg="#f3f4f6").pack(fill="x", pady=10)

        # Section 4: Danger Zone / Deactivation
        tk.Label(main_container, text="Deactivate This Account", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w", pady=(10, 0))
        deact_btn = tk.Button(main_container, text="Deactivate Account", bg="#ef4444", fg="white", font=("Helvetica", 10, "bold"), 
                              padx=20, pady=8, bd=0, cursor="hand2", command=self.archive_account)
        deact_btn.pack(anchor="w", pady=15)

        # --- 3. BULLETPROOF MOUSEWHEEL SCROLLING ---
        def _on_mousewheel(event):
            if getattr(event, 'delta', 0) != 0:
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                if getattr(event, 'num', None) == 4: 
                    canvas.yview_scroll(-1, "units")
                elif getattr(event, 'num', None) == 5: 
                    canvas.yview_scroll(1, "units")

        def _bind_all_children(widget):
            widget.bind("<MouseWheel>", _on_mousewheel, add="+")
            widget.bind("<Button-4>", _on_mousewheel, add="+")
            widget.bind("<Button-5>", _on_mousewheel, add="+")
            for child in widget.winfo_children():
                _bind_all_children(child)

        _bind_all_children(scroll_content)

    def build_about_us_ui(self):
        canvas = tk.Canvas(self.about_frame, bg="#ffffff", highlightthickness=0)
        scrollbar = RoundedScrollbar(self.about_frame, command=canvas.yview)
        
        scroll_content = tk.Frame(canvas, bg="#ffffff")
        canvas_window = canvas.create_window((0, 0), window=scroll_content, anchor="nw")
        
        def resize_canvas(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(canvas_window, width=canvas.winfo_width())

        scroll_content.bind("<Configure>", resize_canvas)
        canvas.bind("<Configure>", resize_canvas)
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(2, 5), pady=20)

        main_container = tk.Frame(scroll_content, bg="#ffffff")
        main_container.pack(fill="both", expand=True, padx=50, pady=40)

        header_container = tk.Frame(main_container, bg="#ffffff")
        header_container.pack(fill="x", pady=(0, 40))

        inner_header = tk.Frame(header_container, bg="#ffffff")
        inner_header.pack(expand=True)

        if self.logo_img:
            tk.Label(inner_header, image=self.logo_img, bg="#ffffff").pack()
            
        tk.Label(inner_header, text="Bloodifind", font=("Helvetica", 20, "bold"), fg="#b91c1c", bg="#ffffff").pack(pady=(10, 5))

        pill_frame = tk.Frame(inner_header, bg="#f3f4f6", padx=15, pady=3)
        pill_frame.pack()
        tk.Label(pill_frame, text="v1.4.0", font=("Helvetica", 9), fg="#6b7280", bg="#f3f4f6").pack()

        def create_section_header(parent, text):
            sec_frame = tk.Frame(parent, bg="#ffffff")
            sec_frame.pack(fill="x", pady=(15, 15))
            tk.Frame(sec_frame, bg="#b91c1c", width=4, height=22).pack(side="left")
            tk.Label(sec_frame, text=text, font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#333333").pack(side="left", padx=(10, 0))

        create_section_header(main_container, "About Bloodifind")
        about_text = "Bloodifind is a dedicated platform designed to streamline the search for blood donors. We connect recipients with donors in real-time through secure profiles and interactive mapping, ensuring help is always within reach."
        
        text_wrapper = tk.Frame(main_container, bg="#ffffff")
        text_wrapper.pack(fill="x", pady=(0, 20))
        
        about_lbl = tk.Label(text_wrapper, text=about_text, font=("Helvetica", 11), bg="#ffffff", fg="#6b7280", justify="left", anchor="w")
        about_lbl.pack(fill="both", expand=True)
        
        def update_wraplength(e):
            about_lbl.config(wraplength=e.width)
        text_wrapper.bind("<Configure>", update_wraplength)

        tk.Frame(main_container, height=1, bg="#f3f4f6").pack(fill="x", pady=15)

        create_section_header(main_container, "Contact Us")
        contact_frame = tk.Frame(main_container, bg="#ffffff")
        contact_frame.pack(fill="x", pady=(0, 20)) 

        def create_contact_row(icon, text):
            row = tk.Frame(contact_frame, bg="#ffffff")
            row.pack(fill="x", pady=6)
            tk.Label(row, text=icon, font=("Helvetica", 12), fg="#b91c1c", bg="#ffffff", width=2, anchor="w").pack(side="left")
            tk.Label(row, text=text, font=("Helvetica", 11), fg="#6b7280", bg="#ffffff").pack(side="left", padx=(5, 0))

        create_contact_row("📍", "Sitio Mapagmahal, Brgy. Pagsawitan, Sta. Cruz, Laguna, Philippines")
        create_contact_row("✉", "bloodifind.app@gmail.com")
        create_contact_row("f", "Laguna Doctors Hospital, Inc.")

        tk.Frame(main_container, height=1, bg="#f3f4f6").pack(fill="x", pady=15)

        create_section_header(main_container, "FAQs")
        faq_frame = tk.Frame(main_container, bg="#ffffff")
        faq_frame.pack(fill="x", pady=(0, 40))

        def create_faq_item(question, answer):
            container = tk.Frame(faq_frame, bg="#ffffff")
            container.pack(fill="x", pady=5)

            header = tk.Frame(container, bg="#ffffff", highlightthickness=1, highlightbackground="#e5e5e5", padx=20, pady=15, cursor="hand2")
            header.pack(fill="x")
            
            q_lbl = tk.Label(header, text=question, font=("Helvetica", 10, "bold"), fg="#333333", bg="#ffffff")
            q_lbl.pack(side="left")
            
            arrow_lbl = tk.Label(header, text="▼", font=("Helvetica", 10), fg="#333333", bg="#ffffff")
            arrow_lbl.pack(side="right")
            
            ans_frame = tk.Frame(container, bg="#fdfdfd", highlightthickness=1, highlightbackground="#e5e5e5")
            
            ans_lbl = tk.Label(ans_frame, text=answer, font=("Helvetica", 11), bg="#fdfdfd", fg="#6b7280", justify="left", anchor="w", padx=20, pady=15)
            ans_lbl.pack(fill="both", expand=True)

            def update_ans_wrap(e):
                ans_lbl.config(wraplength=e.width - 40)
            ans_frame.bind("<Configure>", update_ans_wrap)

            is_expanded = [False] 

            def toggle(event):
                if is_expanded[0]:
                    ans_frame.pack_forget()
                    arrow_lbl.config(text="▼")
                    header.config(bg="#ffffff")
                    is_expanded[0] = False
                else:
                    ans_frame.pack(fill="x", pady=(0, 0)) 
                    arrow_lbl.config(text="▲")
                    header.config(bg="#f9fafb")
                    is_expanded[0] = True
                    
                canvas.update_idletasks()
                canvas.configure(scrollregion=canvas.bbox("all"))

            header.bind("<Button-1>", toggle)
            q_lbl.bind("<Button-1>", toggle)
            arrow_lbl.bind("<Button-1>", toggle)
            
            header.bind("<Enter>", lambda e: header.config(bg="#f9fafb") if not is_expanded[0] else None)
            header.bind("<Leave>", lambda e: header.config(bg="#ffffff") if not is_expanded[0] else None)
            q_lbl.bind("<Enter>", lambda e: header.config(bg="#f9fafb") if not is_expanded[0] else None)
            q_lbl.bind("<Leave>", lambda e: header.config(bg="#ffffff") if not is_expanded[0] else None)
            arrow_lbl.bind("<Enter>", lambda e: header.config(bg="#f9fafb") if not is_expanded[0] else None)
            arrow_lbl.bind("<Leave>", lambda e: header.config(bg="#ffffff") if not is_expanded[0] else None)


        create_faq_item(
            "How do I become a donor?",
            "To become a donor, click the Register link on the homepage or mobile menu and select \"Donor\" from the \"User Type\" dropdown menu. If you are already a registered user, you can easily change your role by clicking the \"Switch to Donor\" button located in the header or inside the menu icon. Once registered, you can toggle your status to \"Available\" to appear on the map."
        )
        
        create_faq_item(
            "Is my location visible to everyone?",
            "No, your exact location is never publicly visible. The Bloodifind map only displays your Barangay (e.g., \"Pagsawitan\" or \"Santisima Cruz\") to help recipients find donors nearby. Your specific street address and contact details remain private and are not displayed on the public map."
        )
        
        create_faq_item(
            "How do I contact a donor?",
            "You can contact a donor by clicking on their User Card on the homepage or the map. This will open a window with their details and a \"Send Message\" button. You must be logged into your account to send a message to a donor."
        )
        
        create_faq_item(
            "Is this service free?",
            "Yes, Bloodifind is a free platform designed to connect recipients with donors in real-time. We do not charge for creating an account or searching for donors. However, please remember that Bloodifind is only a connector, and any medical procedures at the hospital are separate from this service."
        )

        def _on_mousewheel(event):
            if getattr(event, 'delta', 0) != 0:
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                if getattr(event, 'num', None) == 4: 
                    canvas.yview_scroll(-1, "units")
                elif getattr(event, 'num', None) == 5: 
                    canvas.yview_scroll(1, "units")

        def _bind_all_children(widget):
            widget.bind("<MouseWheel>", _on_mousewheel, add="+")
            widget.bind("<Button-4>", _on_mousewheel, add="+")
            widget.bind("<Button-5>", _on_mousewheel, add="+")
            for child in widget.winfo_children():
                _bind_all_children(child)

        _bind_all_children(scroll_content)

    # ==========================================
    # UI COMPONENT HELPERS
    # ==========================================

    def create_sidebar_btn(self, id_name, icon_char, text, command):
        btn_frame = tk.Frame(self.sidebar, bg="#ffffff", cursor="hand2", pady=10, padx=20)
        btn_frame.pack(fill="x", pady=2)
        
        icon_lbl = tk.Label(btn_frame, text=icon_char, font=("Helvetica", 14), bg="#ffffff", fg="#9ca3af", width=2, anchor="center")
        icon_lbl.pack(side="left")

        txt_lbl = tk.Label(btn_frame, text=text, font=("Helvetica", 10, "normal"), bg="#ffffff", fg="#6b7280", padx=10)
        txt_lbl.pack(side="left")

        def on_click(e): command()
        btn_frame.bind("<Button-1>", on_click)
        icon_lbl.bind("<Button-1>", on_click)
        txt_lbl.bind("<Button-1>", on_click)

        self.sidebar_btns[id_name] = {"frame": btn_frame, "icon": icon_lbl, "text": txt_lbl}

    def create_detail_row(self, parent, label, value, reveal=False, status=None):
        row = tk.Frame(parent, bg="#ffffff", pady=5)
        row.pack(fill="x")
        
        tk.Label(row, text=f"{label}:", font=("Helvetica", 10, "bold"), 
                 bg="#ffffff", fg="#111827", width=15, anchor="w").pack(side="left")
        
        self.info_vars[label] = {
            "widget": tk.Label(row, text=value, font=("Helvetica", 10), bg="#ffffff", fg="#6b7280"),
            "full_value": value,
            "is_revealed": False
        }
        self.info_vars[label]["widget"].pack(side="left")

        if reveal:
            reveal_btn = tk.Label(row, text="👁", font=("Helvetica", 9), bg="#ffffff", 
                                  fg="#111827", cursor="hand2")
            reveal_btn.pack(side="left", padx=10)
            reveal_btn.bind("<Button-1>", lambda e, l=label: self.toggle_reveal(l))
        
        if status:
            status_pill = tk.Label(row, text=status, font=("Helvetica", 8, "bold"), 
                                   bg="#ffedd5", fg="#9a3412", padx=8, pady=2)
            status_pill.pack(side="left", padx=10)

    # ==========================================
    # MASKING & DATA LOGIC
    # ==========================================

    def mask_email(self, email):
        try:
            name, domain = email.split('@')
            return f"{name[0]}{'*' * 5}@{domain}"
        except:
            return email

    def mask_phone(self, phone):
        if not phone or len(str(phone)) < 4:
            return "****"
        phone_str = str(phone)
        return f"{'*' * (len(phone_str)-4)}{phone_str[-4:]}"

    def toggle_reveal(self, label):
        data = self.info_vars[label]
        if data["is_revealed"]:
            if label == "Email":
                new_text = self.mask_email(data["full_value"])
            elif label == "Phone Number":
                new_text = self.mask_phone(data["full_value"])
            else:
                new_text = data["full_value"]
            data["is_revealed"] = False
        else:
            new_text = data["full_value"]
            data["is_revealed"] = True
            
        data["widget"].config(text=new_text)

    def load_profile(self):
        conn = get_db_connection()
        if not conn: return
        cursor = conn.cursor(dictionary=True)
        # Added is_available to the fetch request
        cursor.execute("""
            SELECT first_name, last_name, email, blood_type, barangay, is_available 
            FROM users WHERE id = %s
        """, (self.controller.current_user_id,))
        user = cursor.fetchone()
        conn.close()

        if user:
            mapping = {
                "First Name": user['first_name'].title(),
                "Last Name": user['last_name'].title(),
                "Email": user['email'],
                "Blood Type": user['blood_type'],
                "Barangay": user['barangay']
            }

            for label, val in mapping.items():
                self.info_vars[label]["full_value"] = val
                self.info_vars[label]["is_revealed"] = False
                
                if label == "Email":
                    display_val = self.mask_email(val)
                elif label == "Phone Number":
                    display_val = self.mask_phone(val)
                else:
                    display_val = val
                
                self.info_vars[label]["widget"].config(text=display_val)

            # Sync the new toggle switch with the database state
            if hasattr(self, 'avail_switch'):
                if user['is_available'] == 1:
                    self.avail_switch.select()
                    self.avail_switch.configure(text="Available")
                else:
                    self.avail_switch.deselect()
                    self.avail_switch.configure(text="Unavailable")

    # ==========================================
    # ACTION HANDLERS
    # ==========================================
    
    def toggle_availability(self):
        new_status = self.avail_switch.get()
        
        from db_helper import get_db_connection
        conn = get_db_connection()
        if not conn: return
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_available = %s WHERE id = %s", (new_status, self.controller.current_user_id))
        conn.commit()
        conn.close()
        
        if new_status == 1:
            self.avail_switch.configure(text="Available")
        else:
            self.avail_switch.configure(text="Unavailable")

    def toggle_edit(self):
        messagebox.showinfo("Edit", "Profile editing feature is coming soon!")

    def change_password_modal(self):
        if hasattr(self, 'active_overlay') and self.active_overlay.winfo_exists():
            return
        
        root = self.winfo_toplevel()
        root.update_idletasks()
        
        overlay = tk.Toplevel(root)
        self.active_overlay = overlay
        overlay.configure(bg="black")
        overlay.attributes('-alpha', 0.6)
        overlay.overrideredirect(True)
        overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
        
        modal = tk.Toplevel(root)
        self.modal = modal
        modal.overrideredirect(True)
        modal.transient(overlay)
        modal.attributes('-topmost', True) # Forces it above the zoomed window
        
        trans_color = "#808080"
        modal.configure(bg=trans_color)
        try: modal.wm_attributes("-transparentcolor", trans_color)
        except Exception: pass
        
        modal_w, modal_h = 450, 500
        m_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
        m_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
        modal.geometry(f"{modal_w}x{modal_h}+{m_x}+{m_y}")

        inner = ctk.CTkFrame(modal, fg_color="#ffffff", bg_color=trans_color, corner_radius=15)
        inner.pack(fill="both", expand=True, padx=5, pady=5)

        # Header
        header = tk.Frame(inner, bg="#ffffff")
        header.pack(fill="x", padx=25, pady=(25, 10))
        tk.Label(header, text="Change Password", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#111827").pack(side="left")
        
        def close_modal():
            if hasattr(self, 'pw_sync_id'): root.unbind("<Configure>", self.pw_sync_id)
            if hasattr(self, 'pw_focus_id'): root.unbind("<FocusIn>", self.pw_focus_id)
            modal.grab_release()
            modal.destroy()
            overlay.destroy()
            
        close_btn = tk.Button(header, text="✕", font=("Helvetica", 14), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#ffffff", cursor="hand2", command=close_modal)
        close_btn.pack(side="right")

        # Entries Generator
        def create_pw_entry(parent, placeholder_text, is_primary=False):
            bg = ctk.CTkFrame(parent, fg_color="#f9fafb", corner_radius=8, border_width=1, border_color="#d1d5db", height=42)
            bg.pack(fill="x", padx=25, pady=(0, 10))
            bg.pack_propagate(False)
            
            entry = tk.Entry(bg, font=("Helvetica", 11), bg="#f9fafb", bd=0, highlightthickness=0, fg="#9ca3af")
            entry.pack(side="left", fill="both", expand=True, padx=(15, 5), pady=10)
            entry.insert(0, placeholder_text)
            
            def toggle_show():
                if entry.get() != placeholder_text:
                    entry.config(show="" if entry.cget("show") == "*" else "*")
            
            toggle_btn = tk.Button(bg, text="👁", bd=0, bg="#f9fafb", activebackground="#f9fafb", fg="#999999", cursor="hand2", command=toggle_show)
            toggle_btn.pack(side="right", padx=10)
            
            def on_focus_in(e):
                if entry.get() == placeholder_text:
                    entry.delete(0, tk.END)
                    entry.config(fg="#111827", show="*") 
                if is_primary: self.check_pw_strength()
                    
            def on_focus_out(e):
                if not entry.get().strip():
                    entry.config(fg="#9ca3af", show="") 
                    entry.insert(0, placeholder_text)
                if is_primary: self.check_pw_strength()
                    
            entry.bind("<FocusIn>", on_focus_in)
            entry.bind("<FocusOut>", on_focus_out)
            
            if is_primary:
                entry.bind("<KeyRelease>", self.check_pw_strength)
                self.new_pw_entry = entry
                
            return entry

        curr_pw_entry = create_pw_entry(inner, "Current Password")
        new_pw_entry = create_pw_entry(inner, "New Password", is_primary=True)
        conf_pw_entry = create_pw_entry(inner, "Confirm New Password")

        # Dynamic Password Guide
        self.guide_frame = ctk.CTkFrame(inner, fg_color="#f8fafc", corner_radius=8, border_width=1, border_color="#e2e8f0")
        self.guide_frame.pack(fill="x", padx=25, pady=(5, 15))
        
        tk.Label(self.guide_frame, text="🔒 Password Requirements:", font=("Helvetica", 9, "bold"), fg="#475569", bg="#f8fafc", anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        
        self.req_lbl_len = tk.Label(self.guide_frame, text="• At least 8 characters", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_len.pack(fill="x", padx=15, pady=1)
        self.req_lbl_upper = tk.Label(self.guide_frame, text="• 1 uppercase letter", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_upper.pack(fill="x", padx=15, pady=1)
        self.req_lbl_num = tk.Label(self.guide_frame, text="• 1 number", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_num.pack(fill="x", padx=15, pady=1)
        self.req_lbl_spec = tk.Label(self.guide_frame, text="• 1 special character", font=("Helvetica", 8), fg="#64748b", bg="#f8fafc", anchor="w")
        self.req_lbl_spec.pack(fill="x", padx=15, pady=1)
        tk.Frame(self.guide_frame, height=5, bg="#f8fafc").pack()

        # Action Buttons
        btn_frame = tk.Frame(inner, bg="#ffffff")
        btn_frame.pack(fill="x", padx=25, pady=(0, 20), side="bottom")

        def update_password():
            curr_pw = curr_pw_entry.get()
            new_pw = new_pw_entry.get()
            conf_pw = conf_pw_entry.get()
            
            def show_modal_error(title, message, is_warning=False):
                modal.grab_release()                 
                modal.attributes('-topmost', False)  
                
                if is_warning:
                    messagebox.showwarning(title, message, parent=modal)
                else:
                    messagebox.showerror(title, message, parent=modal)
                    
                modal.attributes('-topmost', True)   
                modal.lift()                         
                modal.focus_force()                  
                modal.grab_set()                     

            if "Current Password" in curr_pw or "New Password" in new_pw or "Confirm" in conf_pw:
                show_modal_error("Incomplete", "Please fill in all fields.", is_warning=True)
                return
            
            if new_pw != conf_pw:
                show_modal_error("Error", "New passwords do not match.")
                return
                
            import re
            password_pattern = r"^(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$"
            if not re.match(password_pattern, new_pw):
                show_modal_error("Weak Password", "Password does not meet the requirements. Please follow the guide on the screen.")
                return

            conn = get_db_connection()
            if not conn: return
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT password FROM users WHERE id = %s", (self.controller.current_user_id,))
            user = cursor.fetchone()
            
            if not check_password_hash(user['password'], curr_pw):
                show_modal_error("Error", "Incorrect current password.")
                cursor.close()
                conn.close()
                return
                
            if check_password_hash(user['password'], new_pw):
                show_modal_error("Invalid Password", "Your new password cannot be the same as your old password.", is_warning=True)
                cursor.close()
                conn.close()
                return

            hashed_pw = generate_password_hash(new_pw)
            cursor.execute("UPDATE users SET password = %s WHERE id = %s", (hashed_pw, self.controller.current_user_id))
            conn.commit()
            cursor.close()
            conn.close()
            
            close_modal()
            root.update()
            
            messagebox.showinfo("Success", "Your password has been changed successfully.")

        update_btn = ctk.CTkButton(btn_frame, text="Update", font=("Helvetica", 12, "bold"), fg_color="#22c55e", hover_color="#16a34a", text_color="#ffffff", corner_radius=8, height=40, command=update_password)
        update_btn.pack(side="right")
        
        cancel_btn = ctk.CTkButton(btn_frame, text="Cancel", font=("Helvetica", 12, "bold"), fg_color="#ffffff", text_color="#4b5563", border_width=1, border_color="#d1d5db", hover_color="#f9fafb", corner_radius=8, height=40, command=close_modal)
        cancel_btn.pack(side="right", padx=(0, 10))

        def sync_windows(e=None):
            if e and e.widget != root: return
            if overlay.winfo_exists():
                overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
            if modal.winfo_exists():
                new_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
                new_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
                modal.geometry(f"{modal_w}x{modal_h}+{new_x}+{new_y}")
            
        self.pw_sync_id = root.bind("<Configure>", sync_windows, add="+")

        def restore_focus(e):
            if e.widget == root:
                if overlay.winfo_exists(): overlay.lift()
                if modal.winfo_exists(): modal.lift()
        self.pw_focus_id = root.bind("<FocusIn>", restore_focus, add="+")

        def final_show():
            if overlay.winfo_exists(): overlay.lift()
            if modal.winfo_exists():
                modal.lift()
                modal.focus_force()
                modal.grab_set()
                
        root.after(20, final_show)

    def check_pw_strength(self, event=None):
        if not hasattr(self, 'new_pw_entry') or not self.new_pw_entry: return
        pw = self.new_pw_entry.get()
        if pw == "New Password": pw = ""
            
        import re
        length_ok = len(pw) >= 8
        upper_ok = bool(re.search(r'[A-Z]', pw))
        num_ok = bool(re.search(r'\d', pw))
        spec_ok = bool(re.search(r'[^A-Za-z0-9]', pw))
        
        self.req_lbl_len.config(fg="#16a34a" if length_ok else "#64748b", text="✓ At least 8 characters" if length_ok else "• At least 8 characters")
        self.req_lbl_upper.config(fg="#16a34a" if upper_ok else "#64748b", text="✓ 1 uppercase letter" if upper_ok else "• 1 uppercase letter")
        self.req_lbl_num.config(fg="#16a34a" if num_ok else "#64748b", text="✓ 1 number" if num_ok else "• 1 number")
        self.req_lbl_spec.config(fg="#16a34a" if spec_ok else "#64748b", text="✓ 1 special character" if spec_ok else "• 1 special character")

    def archive_account(self):
        if messagebox.askyesno("Confirm", "Are you sure you want to deactivate your account?"):
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET is_archived = 1, is_available = 0 WHERE id = %s", (self.controller.current_user_id,))
            conn.commit()
            conn.close()
            messagebox.showinfo("Deactivated", "Your account has been deactivated. Logging out.")
            self.controller.current_user_id = None
            self.controller.show_frame("LoginFrame")

# ==========================================
# ADMIN FRAMES
# ==========================================






# ==========================================
# NEW USER FRAMES (MAP & CHAT)
# ==========================================

class DashboardMapFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#f4f4f9")
        self.controller = controller
        
        # Store references so images aren't garbage collected
        self.card_images = []
        self.red_pin_icon = self.create_smooth_pin("#b91c1c")
        self.grey_pin_icon = self.create_smooth_pin("#9ca3af")
        self.current_filter = "All"
        self.last_selected_brgy = None
        
        self.barangays = {
            "Alipit": [14.2345, 121.4127], "Bagumbayan": [14.2742, 121.3966],
            "Bubukal": [14.2632, 121.4026], "Calios": [14.2803, 121.4040],
            "Duhat": [14.2561, 121.3778], "Gatid": [14.2646, 121.3821],
            "Jasaan": [14.2235, 121.3917], "Labuin": [14.2541, 121.3961],
            "Malinao": [14.2344, 121.3971], "Oogong": [14.2263, 121.4011],
            "Pagsawitan": [14.2723, 121.4238], "Palasan": [14.2526, 121.4192],
            "Patimbao": [14.2705, 121.4147], "Barangay I": [14.2772, 121.4177],
            "Barangay II": [14.2799, 121.4161], "Barangay III": [14.2821, 121.4151],
            "Barangay IV": [14.2839, 121.4146], "Barangay V": [14.2853, 121.4130],
            "San Jose": [14.2385, 121.4075], "San Juan": [14.2497, 121.4070],
            "San Pablo Norte": [14.2867, 121.4170], "San Pablo Sur": [14.2807, 121.4215],
            "Santisima Cruz": [14.2920, 121.4095], "Santo Angel Central": [14.2849, 121.4082],
            "Santo Angel Norte": [14.2917, 121.4047], "Santo Angel Sur": [14.2807, 121.4119]
        }

        header = tk.Frame(self, bg="#ffffff", height=70, highlightbackground="#e5e5e5", highlightthickness=1)
        header.pack(fill="x")
        
        self.logo_img = None
        try:
            if os.path.exists(LOGO_FILE):
                img = Image.open(LOGO_FILE).resize((40, 40), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(header, image=self.logo_img, bg="#ffffff").pack(side="left", padx=(30, 10), pady=15)
        except Exception: pass
            
        tk.Label(header, text="BloodiFind", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#b91c1c").pack(side="left", pady=15)

        nav_frame = tk.Frame(header, bg="#ffffff")
        nav_frame.pack(side="right", padx=30, pady=15)
        
        back_btn = ctk.CTkButton(
            nav_frame,
            text="←", 
            font=("Helvetica", 20, "bold"),
            width=38,
            height=38,
            corner_radius=19,
            fg_color="#f3f4f6",
            text_color="#111827",
            hover_color="#e5e7eb",
            cursor="hand2",
            command=lambda: controller.show_frame("DashboardFrame") 
        )
        back_btn.pack(side="right", padx=10)

        main_layout = tk.Frame(self, bg="#f4f4f9")
        main_layout.pack(fill="both", expand=True, padx=20, pady=20)

        self.map_widget = TkinterMapView(main_layout, corner_radius=15)
        self.map_widget.pack(side="left", fill="both", expand=True)
        self.map_widget.set_position(14.2792, 121.4164) 
        self.map_widget.set_zoom(14)

        # --- NATIVE SIDEBAR CANVAS ---
        self.sidebar = tk.Frame(main_layout, bg="#ffffff", width=420, highlightthickness=1, highlightbackground="#cccccc")
        self.sidebar.pack(side="right", fill="y", padx=(20, 0))
        self.sidebar.pack_propagate(False)
        
        self.card_list_canvas = tk.Canvas(self.sidebar, bg="#ffffff", highlightthickness=0)
        self.card_list_scroll = RoundedScrollbar(self.sidebar, command=self.card_list_canvas.yview)
        self.card_list_canvas.configure(yscrollcommand=self.card_list_scroll.set)
        
        self.card_list_canvas.pack(side="left", fill="both", expand=True)
        self.card_list_scroll.pack(side="right", fill="y", padx=(2, 5), pady=20)

        def _on_mousewheel(event):
            if getattr(event, 'delta', 0) != 0:
                self.card_list_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                if getattr(event, 'num', None) == 4:
                    self.card_list_canvas.yview_scroll(-1, "units")
                elif getattr(event, 'num', None) == 5:
                    self.card_list_canvas.yview_scroll(1, "units")

        self.card_list_canvas.bind("<Enter>", lambda e: self.card_list_canvas.bind_all("<MouseWheel>", _on_mousewheel))
        self.card_list_canvas.bind("<Leave>", lambda e: self.card_list_canvas.unbind_all("<MouseWheel>"))

        self.reset_sidebar()

    def reset_sidebar(self):
        self.card_list_canvas.delete("all")
        self.card_images.clear()
        self.card_list_canvas.create_text(210, 100, text="Select a marker on the map\nto view available donors.", font=("Helvetica", 11), fill="#999999", justify="center")
        self.card_list_canvas.configure(scrollregion=(0, 0, 420, 200))

    def create_smooth_pin(self, hex_color, width=28, height=40, scale=4):
        w, h = width * scale, height * scale
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        
        r = w 
        draw.ellipse((0, 0, w, r), fill=hex_color)
        
        left_point = (w * 0.15, r * 0.75)
        right_point = (w * 0.85, r * 0.75)
        bottom_point = (w / 2, h)
        draw.polygon([left_point, right_point, bottom_point], fill=hex_color)
        
        inner_r = w / 4
        center_x, center_y = w / 2, w / 2
        draw.ellipse((center_x - inner_r, center_y - inner_r, center_x + inner_r, center_y + inner_r), fill="white")
        
        img = img.resize((width, height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def draw_rounded_rect(self, canvas, x1, y1, x2, y2, radius=25, **kwargs):
        points = [x1+radius, y1, x1+radius, y1, x2-radius, y1, x2-radius, y1, 
                  x2, y1, x2, y1+radius, x2, y1+radius, x2, y2-radius, 
                  x2, y2-radius, x2, y2, x2-radius, y2, x2-radius, y2, 
                  x1+radius, y2, x1+radius, y2, x1, y2, x1, y2-radius, 
                  x1, y2-radius, x1, y1+radius, x1, y1+radius, x1, y1]
        return canvas.create_polygon(points, **kwargs, smooth=True)

    def get_blood_color(self, blood_type):
        colors = {
            "A+": "#f97316", "O+": "#ef4444", "O-": "#b91c1c",
            "AB-": "#b45309", "B+": "#fbd38d", "B-": "#d97706",
            "AB+": "#fcd34d", "A-": "#ea580c"
        }
        return colors.get(blood_type, "#ef4444")

    def create_smooth_badge(self, width, height, radius, hex_color):
        scale = 4 
        big_w, big_h = width * scale, height * scale
        img = Image.new("RGBA", (big_w, big_h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, big_w - 1, big_h - 1), radius=radius*scale, fill=hex_color)
        img = img.resize((width, height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def refresh_map(self):
        self.map_widget.delete_all_marker()
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Exclude admins, archived users, and the currently logged-in user from the map counts
        # Exclude admins, archived users, unverified users, and the currently logged-in user
        cursor.execute("""
            SELECT barangay, COUNT(*) as count 
            FROM users 
            WHERE is_admin = 0 AND is_archived = 0 AND is_verified = 1 AND id != %s 
            GROUP BY barangay
        """, (self.controller.current_user_id,))
        
        donor_counts = {row['barangay']: row['count'] for row in cursor.fetchall()}
        conn.close()

        for name, coords in self.barangays.items():
            count = donor_counts.get(name, 0)
            
            # This logic will now correctly turn the pin red if ANY non-admin, other user is there
            icon_to_use = self.red_pin_icon if count > 0 else self.grey_pin_icon
            
            self.map_widget.set_marker(
                coords[0], coords[1], 
                icon=icon_to_use,
                data=name,  
                command=self.on_marker_click
            )

    def on_marker_click(self, marker):
        brgy_name = marker.data
        self.show_details(brgy_name)

    def show_details(self, brgy, filter_type="All"):
        self.current_filter = filter_type
        
        # 1. Clear old data from canvas
        self.card_list_canvas.delete("all")
        self.card_images.clear()

        # 2. Render Header and Filter UI
        self.card_list_canvas.create_text(210, 30, text=f"Users in {brgy}", font=("Helvetica", 14, "bold"), fill="#b91c1c")

        filter_options = ["All", "Donor", "Recipient"]
        for i, f in enumerate(filter_options):
            btn_x = 105 + (i * 100)
            fill_color = "#b91c1c" if self.current_filter == f else "#e5e7eb"
            text_color = "white" if self.current_filter == f else "#374151"
            
            rect = self.draw_rounded_rect(self.card_list_canvas, btn_x-45, 50, btn_x+45, 75, radius=10, fill=fill_color)
            txt = self.card_list_canvas.create_text(btn_x, 62, text=f, fill=text_color, font=("Helvetica", 9, "bold"))
            
            # Click command
            def make_cmd(f_type): return lambda e: self.show_details(brgy, f_type)
            
            # Bind click events
            self.card_list_canvas.tag_bind(rect, "<Button-1>", make_cmd(f))
            self.card_list_canvas.tag_bind(txt, "<Button-1>", make_cmd(f))
            
            # --- ADDED: Hover Pointer Effects ---
            def on_enter(e): self.card_list_canvas.config(cursor="hand2")
            def on_leave(e): self.card_list_canvas.config(cursor="")
            
            self.card_list_canvas.tag_bind(rect, "<Enter>", on_enter)
            self.card_list_canvas.tag_bind(rect, "<Leave>", on_leave)
            self.card_list_canvas.tag_bind(txt, "<Enter>", on_enter)
            self.card_list_canvas.tag_bind(txt, "<Leave>", on_leave)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Add filters for is_admin = 0, is_verified = 1, and exclude the current user's ID
        sql = "SELECT * FROM users WHERE barangay = %s AND is_archived = 0 AND is_admin = 0 AND is_verified = 1 AND id != %s"
        params = [brgy, self.controller.current_user_id]
        
        if self.current_filter == "Donor": 
            sql += " AND is_donor = 1"
        elif self.current_filter == "Recipient": 
            sql += " AND is_donor = 0"
    
        cursor.execute(sql, params)
        donors = cursor.fetchall()
        conn.close()

        # 4. Render Cards (Matches DashboardFrame logic exactly)
        start_y = 100
        card_w, card_h = 350, 150
        padding_y = 20
        start_x = 35

        for i, u in enumerate(donors):
            name = f"{u['first_name']}".title()
            role = "Donor" if u['is_donor'] == 1 else "Recipient"
            y = start_y + i * (card_h + padding_y)
            tag = f"card_{u['id']}"
            shared_tags = (tag, "all_cards")
            
            # Shadow Layers
            self.draw_rounded_rect(self.card_list_canvas, start_x+8, y+8, start_x+352, y+152, radius=12, fill="#d1d5db", outline="", tags=shared_tags)
            self.draw_rounded_rect(self.card_list_canvas, start_x+7, y+7, start_x+349, y+149, radius=12, fill="#e5e7eb", outline="", tags=shared_tags)

            # Main Background
            bg_id = self.draw_rounded_rect(self.card_list_canvas, start_x+5, y+5, start_x+345, y+145, radius=12, fill="#ffffff", outline="#E2E2E2", width=1, tags=shared_tags)
            
            # Blood Badge
            badge_color = self.get_blood_color(u['blood_type'])
            badge_img = self.create_smooth_badge(46, 36, 14, badge_color)
            self.card_images.append(badge_img) 
            self.card_list_canvas.create_image(start_x+40, y+35, image=badge_img, anchor="center", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+40, y+35, text=u['blood_type'], fill="#ffffff", font=("Helvetica", 11, "bold"), tags=shared_tags)
            
            # Status Pill
            status_text = "● Available" if u['is_available'] else "● Unavailable"
            status_bg = "#dcfce7" if u['is_available'] else "#f3f4f6"
            status_fg = "#166534" if u['is_available'] else "#9ca3af"
            self.draw_rounded_rect(self.card_list_canvas, start_x+250, y+18, start_x+335, y+42, radius=12, fill=status_bg, outline="", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+292, y+30, text=status_text, fill=status_fg, font=("Helvetica", 8, "bold"), tags=shared_tags)
            
            # Role Pill
            role_bg = "#ffe4e6" if role == "Donor" else "#e0f2fe"
            role_fg = "#ef4444" if role == "Donor" else "#3b82f6"
            self.draw_rounded_rect(self.card_list_canvas, start_x+165, y+18, start_x+240, y+42, radius=12, fill=role_bg, outline="", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+202, y+30, text=f"● {role}", fill=role_fg, font=("Helvetica", 8, "bold"), tags=shared_tags)
            
            # Text Info
            self.card_list_canvas.create_text(start_x+20, y+75, text="👤", fill="#6b7280", font=("Helvetica", 11), anchor="w", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+42, y+75, text=name, fill="#374151", font=("Helvetica", 12, "bold"), anchor="w", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+20, y+105, text="📍", fill="#9ca3af", font=("Helvetica", 11), anchor="w", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+42, y+105, text=f"{u['barangay']}, Santa Cruz", fill="#6b7280", font=("Helvetica", 10), anchor="w", tags=shared_tags)

            # Button
            btn_id = self.draw_rounded_rect(self.card_list_canvas, start_x+225, y+85, start_x+335, y+120, radius=17, fill="#ef4444", outline="", tags=shared_tags)
            self.card_list_canvas.create_text(start_x+280, y+102.5, text="👁 View Profile", fill="#ffffff", font=("Helvetica", 9, "bold"), tags=shared_tags)

            # Interactions
            def bind_events(current_tag, bg, btn, uid, uname, ubtype, ubrgy):
                def on_enter(e):
                    self.card_list_canvas.itemconfig(bg, fill="#fde7e7")
                    self.card_list_canvas.itemconfig(btn, fill="#dc2626")
                    # Set the mouse pointer to a hand icon
                    self.card_list_canvas.config(cursor="hand2")
                    
                def on_leave(e):
                    self.card_list_canvas.itemconfig(bg, fill="#ffffff")
                    self.card_list_canvas.itemconfig(btn, fill="#ef4444")
                    # Reset the mouse pointer to standard
                    self.card_list_canvas.config(cursor="")
                    
                def on_click(e):
                    self.open_user_modal(uid, uname, ubtype, ubrgy)

                # Bind events to the shadow/card and the button
                self.card_list_canvas.tag_bind(current_tag, "<Enter>", on_enter)
                self.card_list_canvas.tag_bind(current_tag, "<Leave>", on_leave)
                self.card_list_canvas.tag_bind(current_tag, "<Button-1>", on_click)
                self.card_list_canvas.tag_bind(btn, "<Button-1>", on_click)

            bind_events(tag, bg_id, btn_id, u['id'], name, u['blood_type'], u['barangay'])

        self.card_list_canvas.configure(scrollregion=(0, 0, 420, start_y + len(donors)*(card_h + padding_y) + 40))

    def open_user_modal(self, user_id, name, blood_type, barangay):
        if hasattr(self, 'active_overlay') and self.active_overlay.winfo_exists():
            return 
            
        root = self.winfo_toplevel()
        root.update() 
        
        overlay = tk.Toplevel(root)
        self.active_overlay = overlay 
        
        overlay.configure(bg="black")
        overlay.attributes('-alpha', 0.5)
        overlay.overrideredirect(True)
        
        modal = tk.Toplevel(overlay)
        modal.overrideredirect(True)
        
        transparent_color = "#000001" 
        modal.configure(bg=transparent_color)
        
        try:
            modal.wm_attributes("-transparentcolor", transparent_color)
        except Exception: pass 

        modal_w, modal_h = 400, 380

        bg_canvas = tk.Canvas(modal, width=modal_w, height=modal_h, bg=transparent_color, highlightthickness=0)
        bg_canvas.pack(fill="both", expand=True)

        def create_smooth_bg(w, h, r):
            scale = 4
            img = Image.new("RGBA", (w * scale, h * scale), (255, 255, 255, 0))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle((0, 0, (w * scale) - 1, (h * scale) - 1), radius=r * scale, fill="#ffffff", outline="#cccccc", width=1 * scale)
            return ImageTk.PhotoImage(img.resize((w, h), Image.Resampling.LANCZOS))

        modal.bg_img = create_smooth_bg(modal_w, modal_h, 20)
        bg_canvas.create_image(0, 0, image=modal.bg_img, anchor="nw")

        def apply_centering():
            if not overlay.winfo_exists(): return
            
            app_w, app_h = root.winfo_width(), root.winfo_height()
            app_x, app_y = root.winfo_rootx(), root.winfo_rooty()
            
            overlay.geometry(f"{app_w}x{app_h}+{app_x}+{app_y}")
            
            m_x = app_x + (app_w // 2) - (modal_w // 2)
            m_y = app_y + (app_h // 2) - (modal_h // 2)
            modal.geometry(f"{modal_w}x{modal_h}+{m_x}+{m_y}")

        apply_centering()

        def sync_windows(e=None):
            if e and e.widget != root: return
            apply_centering()
        
        sync_id = root.bind("<Configure>", sync_windows, add="+")

        def close_modal():
            modal.grab_release()
            root.unbind("<Configure>", sync_id)
            overlay.destroy()

        inner = tk.Frame(bg_canvas, bg="#ffffff")
        bg_canvas.create_window(modal_w//2, modal_h//2, window=inner, width=modal_w-20, height=modal_h-20)

        header_frame = tk.Frame(inner, bg="#ffffff")
        header_frame.pack(fill="x", padx=15, pady=(15, 10))
        
        tk.Label(header_frame, text="User Details", font=("Helvetica", 14, "bold"), bg="#ffffff", fg="#333333").pack(side="left")
        close_btn = tk.Button(header_frame, text="✕", font=("Helvetica", 12), bg="#ffffff", fg="#666666", bd=0, activebackground="#f3f4f6", cursor="hand2", command=close_modal)
        close_btn.pack(side="right")

        info_frame = tk.Frame(inner, bg="#ffffff")
        info_frame.pack(fill="x", padx=15, pady=5)
        
        def create_info_row(label_text, value_text):
            row = tk.Frame(info_frame, bg="#ffffff")
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label_text, font=("Helvetica", 10, "bold"), fg="#b91c1c", bg="#ffffff").pack(side="left")
            tk.Label(row, text=value_text, font=("Helvetica", 10), fg="#333333", bg="#ffffff").pack(side="left")
            
        create_info_row("Name: ", name)
        create_info_row("ID: ", f"#{user_id}")
        create_info_row("Blood Type: ", blood_type)
        create_info_row("Location: ", f"{barangay}, Santa Cruz")

        text_frame = tk.Frame(inner, bg="#ffffff", highlightthickness=1, highlightbackground="#e5e5e5", bd=0)
        text_frame.pack(fill="both", expand=True, padx=15, pady=(15, 15))
        
        msg_box = tk.Text(text_frame, font=("Helvetica", 10), fg="#999999", relief="flat", padx=10, pady=10, height=5)
        msg_box.pack(fill="both", expand=True)
        msg_box.insert("1.0", "Type your message here...")
        
        def on_focus_in(e):
            if msg_box.get("1.0", "end-1c") == "Type your message here...":
                msg_box.delete("1.0", "end")
                msg_box.config(fg="#333333")
                
        def on_focus_out(e):
            if not msg_box.get("1.0", "end-1c").strip():
                msg_box.insert("1.0", "Type your message here...")
                msg_box.config(fg="#999999")
                
        msg_box.bind("<FocusIn>", on_focus_in)
        msg_box.bind("<FocusOut>", on_focus_out)

        btn_frame = tk.Frame(inner, bg="#ffffff")
        btn_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        def send_message():
                content = msg_box.get("1.0", "end-1c").strip()
                if not content or content == "Type your message here...":
                    messagebox.showwarning("Empty Message", "Please type a message first.", parent=modal)
                    return
                    
                try:
                    from db_helper import get_db_connection
                    conn = get_db_connection()
                    cursor = conn.cursor(dictionary=True)
                    current_user = self.controller.current_user_id
                    
                    cursor.execute("""
                        SELECT id FROM chat_requests 
                        WHERE (requester_id = %s AND donor_id = %s) 
                           OR (requester_id = %s AND donor_id = %s)
                    """, (current_user, user_id, user_id, current_user))
                    
                    existing_request = cursor.fetchall()
                    
                    if not existing_request:
                        cursor.execute("INSERT INTO chat_requests (requester_id, donor_id, status) VALUES (%s, %s, 'pending')", (current_user, user_id))
                    
                    cursor.execute("""
                        INSERT INTO messages (sender_id, receiver_id, message, is_read) 
                        VALUES (%s, %s, %s, 0)
                    """, (current_user, user_id, content))
                    
                    conn.commit()
                    conn.close()
                    
                    close_modal()
                    messagebox.showinfo("Success", f"Message sent to {name}!", parent=root)
                    self.controller.show_frame("ChatRequestsFrame")
                    
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to send message: {e}", parent=modal)

        send_btn = tk.Button(btn_frame, text="Send Message", font=("Helvetica", 10, "bold"), 
                              bg="#e10000", fg="#ffffff", activebackground="#cc0000", 
                              activeforeground="#ffffff", bd=0, padx=15, pady=8, 
                              cursor="hand2", command=send_message)
        send_btn.pack(side="left")

        def final_show():
            overlay.lift()
            modal.lift()
            modal.focus_force()
            modal.grab_set()
            
        root.after(10, final_show)

class ChatRequestsFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="#ffffff")
        self.controller = controller
        self.current_chat_partner_id = None
        self.current_chat_partner_name = ""
        self.current_partner_bt = "" 
        
        # --- NEW STATE TRACKERS ---
        self.current_role_filter = "All"
        self.show_unread_only = False
        self.show_archived_only = False
        self.search_query = ""
        
        self._last_req_data = None
        self._last_chat_data = None

        # ==========================================
        # 1. HEADER 
        # ==========================================
        header = tk.Frame(self, bg="#ffffff", height=70, highlightbackground="#e5e5e5", highlightthickness=1)
        header.pack(fill="x")
        
        self.logo_img = None
        try:
            if os.path.exists(LOGO_FILE):
                img = Image.open(LOGO_FILE).resize((40, 40), Image.Resampling.LANCZOS)
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(header, image=self.logo_img, bg="#ffffff").pack(side="left", padx=(30, 10), pady=15)
        except: pass
            
        tk.Label(header, text="BloodiFind", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#b91c1c").pack(side="left", pady=15)
        tk.Label(header, text="| Messages", font=("Helvetica", 12), bg="#ffffff", fg="#666666").pack(side="left", padx=10, pady=15)

        nav_frame = tk.Frame(header, bg="#ffffff")
        nav_frame.pack(side="right", padx=30, pady=15)
        
        back_btn = ctk.CTkButton(
            nav_frame,
            text="←", 
            font=("Helvetica", 20, "bold"),
            width=38,
            height=38,
            corner_radius=19,
            fg_color="#f3f4f6",
            text_color="#111827",
            hover_color="#e5e7eb",
            cursor="hand2",
            command=lambda: controller.show_frame("DashboardFrame") 
        )
        back_btn.pack(side="right", padx=10)

        # ==========================================
        # 2. MAIN SPLIT-PANE LAYOUT
        # ==========================================
        self.content_container = tk.Frame(self, bg="#ffffff")
        self.content_container.pack(fill="both", expand=True)

        # --- LEFT PANEL: THREAD LIST ---
        # FIX: Added highlightcolor to prevent border darkening
        self.thread_panel = tk.Frame(self.content_container, bg="#ffffff", width=350, highlightthickness=1, highlightbackground="#e5e5e5", highlightcolor="#e5e5e5")
        self.thread_panel.pack(side="left", fill="y")
        self.thread_panel.pack_propagate(False)

        self.thread_header = tk.Frame(self.thread_panel, bg="#ffffff", padx=20, pady=20)
        self.thread_header.pack(fill="x")
        self.thread_header_lbl = tk.Label(self.thread_header, text="Messages", font=("Helvetica", 18, "bold"), bg="#ffffff")
        self.thread_header_lbl.pack(side="left")
        
        icons_frame = tk.Frame(self.thread_header, bg="#ffffff")
        icons_frame.pack(side="right")
        
        # Archive Icon
        self.archive_icon = tk.Label(icons_frame, text="🗃", font=("Segoe UI Emoji", 14), bg="#ffffff", fg="#666666", cursor="hand2")
        self.archive_icon.pack(side="right", padx=(10, 0))
        self.archive_icon.bind("<Button-1>", self.toggle_archived)

        # Search Icon
        self.search_icon = tk.Label(icons_frame, text="🔍", font=("Segoe UI Emoji", 14), bg="#ffffff", fg="#666666", cursor="hand2")
        self.search_icon.pack(side="right")
        self.search_icon.bind("<Button-1>", self.toggle_search)

        # Hidden Search Bar
        self.search_frame = tk.Frame(self.thread_panel, bg="#ffffff", padx=20)
        self.search_entry_bg = ctk.CTkFrame(self.search_frame, fg_color="#f9fafb", corner_radius=12, border_width=1, border_color="#d1d5db", height=35)
        self.search_entry_bg.pack(fill="x", expand=True)
        self.search_entry_bg.pack_propagate(False)
        self.search_entry = tk.Entry(self.search_entry_bg, font=("Helvetica", 11), bg="#f9fafb", bd=0, highlightthickness=0, fg="#111827")
        self.search_entry.pack(fill="both", expand=True, padx=12, pady=5)
        self.search_entry.bind("<KeyRelease>", self.on_search_type)

        # Filter Pills 
        filter_frame = tk.Frame(self.thread_panel, bg="#ffffff", padx=20)
        filter_frame.pack(fill="x", pady=(0, 15))
        
        # "All" is now a Dropdown Trigger
        self.btn_role_filter = ctk.CTkButton(filter_frame, text="All ⌄", width=80, height=30, font=("Helvetica", 11, "bold"), 
                                     fg_color="#111827", text_color="#ffffff", hover_color="#374151", corner_radius=15)
        self.btn_role_filter.pack(side="left", padx=(0, 8))
        self.btn_role_filter.bind("<Button-1>", self.show_role_dropdown)
        
        self.btn_unread = ctk.CTkButton(filter_frame, text="Unread", width=75, height=30, font=("Helvetica", 11, "bold"), 
                                        fg_color="#ffffff", text_color="#111827", border_width=1, border_color="#e5e5e5", 
                                        hover_color="#f3f4f6", corner_radius=15, command=self.toggle_unread)
        self.btn_unread.pack(side="left")

        # FIX: Upgraded to CTkScrollbar for sleek modern look
        self.conv_canvas = tk.Canvas(self.thread_panel, bg="#ffffff", highlightthickness=0)
        self.conv_scroll = ctk.CTkScrollbar(
            self.thread_panel, orientation="vertical", command=self.conv_canvas.yview,
            fg_color="transparent", button_color="#d1d5db", button_hover_color="#9ca3af"
        )
        self.conv_list = tk.Frame(self.conv_canvas, bg="#ffffff")
        
        self.conv_list.bind("<Configure>", lambda e: self.conv_canvas.configure(scrollregion=self.conv_canvas.bbox("all")))
        self.conv_canvas_window = self.conv_canvas.create_window((0, 0), window=self.conv_list, anchor="nw", width=350)
        self.conv_canvas.configure(yscrollcommand=self.conv_scroll.set)
        
        self.conv_scroll.pack(side="right", fill="y", padx=2, pady=10)
        self.conv_canvas.pack(side="left", fill="both", expand=True)

        # --- RIGHT PANEL: CHAT DISPLAY ---
        self.chat_panel = tk.Frame(self.content_container, bg="#ffffff")
        self.chat_panel.pack(side="left", fill="both", expand=True)

        self.empty_frame = tk.Frame(self.chat_panel, bg="#ffffff")
        self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(self.empty_frame, text="✉", font=("Helvetica", 50), bg="#ffffff", fg="#e5e5e5").pack()
        tk.Label(self.empty_frame, text="Select a conversation", font=("Helvetica", 14, "bold"), bg="#ffffff").pack(pady=(10, 0))

        self.active_chat_frame = tk.Frame(self.chat_panel, bg="#ffffff")

        # 1. Top Contact Bar
        self.chat_top_bar = tk.Frame(self.active_chat_frame, bg="#ffffff", height=70, highlightthickness=1, highlightbackground="#e5e5e5")
        self.chat_top_bar.pack(fill="x")
        self.chat_top_bar.pack_propagate(False)
        
        self.chat_header_avatar_bg = ctk.CTkFrame(self.chat_top_bar, width=40, height=40, corner_radius=20, fg_color="#ef4444")
        self.chat_header_avatar_bg.pack_propagate(False)
        self.chat_header_avatar_bg.pack(side="left", padx=(20, 10), pady=15)
        
        self.chat_header_avatar_text = ctk.CTkLabel(self.chat_header_avatar_bg, text="", text_color="white", font=("Helvetica", 11, "bold"))
        self.chat_header_avatar_text.place(relx=0.5, rely=0.5, anchor="center") 
        
        self.chat_name_label = tk.Label(self.chat_top_bar, text="", font=("Helvetica", 13, "bold"), bg="#ffffff", fg="#111827")
        self.chat_name_label.pack(side="left")

        # Dropdown Menu 3-Dot Button
        self.dot_btn = tk.Button(self.chat_top_bar, text="⋮", font=("Helvetica", 18, "bold"), bg="#ffffff", fg="#666666", bd=0, activebackground="#f3f4f6", cursor="hand2")
        self.dot_btn.pack(side="right", padx=(0, 20), pady=20)
        self.dot_btn.bind("<Button-1>", self.show_dropdown_menu)

        self.chat_role_frame = ctk.CTkFrame(self.chat_top_bar, fg_color="#e0f2fe", corner_radius=12, height=24)
        self.chat_role_frame.pack(side="right", padx=(10, 10), pady=23)
        self.chat_role_label = tk.Label(self.chat_role_frame, text="RECIPIENT", font=("Helvetica", 8, "bold"), bg="#e0f2fe", fg="#0284c7")
        self.chat_role_label.pack(padx=12, pady=3)

        # 2. Notification Banner
        self.request_notif_wrapper = tk.Frame(self.active_chat_frame, bg="#ffffff")
        self.request_notif_wrapper.pack(fill="x")
        
        self.request_notif_frame = None

        # 3. Message Input Area (Bottom)
        msg_input_frame = tk.Frame(self.active_chat_frame, bg="#ffffff", pady=15, padx=20)
        msg_input_frame.pack(fill="x", side="bottom")
        
        entry_bg = ctk.CTkFrame(msg_input_frame, fg_color="#f4f4f5", corner_radius=22, height=45)
        entry_bg.pack(side="left", fill="x", expand=True, padx=(0, 15))
        entry_bg.pack_propagate(False)
        
        self.msg_entry = tk.Entry(entry_bg, font=("Helvetica", 11), bg="#f4f4f5", bd=0, highlightthickness=0, fg="#333333", insertbackground="#333333")
        self.msg_entry.pack(fill="both", expand=True, padx=20, pady=12)
        self.msg_entry.insert(0, "Type a message...")
        
        self.msg_entry.bind("<FocusIn>", self._on_entry_focus_in)
        self.msg_entry.bind("<FocusOut>", self._on_entry_focus_out)
        self.msg_entry.bind("<Return>", lambda e: self.send_message())
        
        self.send_btn_canvas = tk.Canvas(msg_input_frame, width=44, height=44, bg="#ffffff", highlightthickness=0, cursor="hand2")
        self.send_btn_canvas.pack(side="right")
        self.send_bg_id = self.draw_rounded_rect(self.send_btn_canvas, 2, 2, 42, 42, radius=20, fill="#8b0000", outline="")
        self.send_txt_id = self.send_btn_canvas.create_text(22, 22, text="↑", fill="white", font=("Helvetica", 18, "bold"))
        
        # FIX: Added "<Button-1>" to correctly bind click events without crashing Tkinter
        self.send_btn_canvas.tag_bind(self.send_bg_id, "<Button-1>", lambda e: self.send_message())
        self.send_btn_canvas.tag_bind(self.send_txt_id, "<Button-1>", lambda e: self.send_message())

        # 4. Main Scrollable Chat Area
        self.chat_canvas = tk.Canvas(self.active_chat_frame, bg="#ffffff", highlightthickness=0)
        self.chat_scroll = RoundedScrollbar(self.active_chat_frame, command=self.chat_canvas.yview)
        self.chat_inner_frame = tk.Frame(self.chat_canvas, bg="#ffffff")
        
        self.chat_inner_frame.bind("<Configure>", lambda e: self.chat_canvas.configure(scrollregion=self.chat_canvas.bbox("all")))
        self.chat_canvas_window = self.chat_canvas.create_window((0, 0), window=self.chat_inner_frame, anchor="nw")
        self.chat_canvas.bind("<Configure>", lambda e: self.chat_canvas.itemconfig(self.chat_canvas_window, width=e.width))
        self.chat_canvas.configure(yscrollcommand=self.chat_scroll.set)
        
        self.chat_canvas.pack(side="left", fill="both", expand=True)
        self.chat_scroll.pack(side="right", fill="y", padx=5, pady=10)
        
        # Apply smooth scroll to chat area
        self.apply_smooth_scroll(self.chat_canvas, self.chat_inner_frame)

        self.load_requests()
        self.auto_refresh()

    # ==========================================
    # UTILITIES & DATA FETCHING
    # ==========================================

    def apply_smooth_scroll(self, canvas, inner_frame):
        """FIX: Applies smooth scrolling natively and recursively to children without breaking global bindings."""
        def _on_mousewheel(event):
            scroll_dir = -1 if event.delta > 0 else 1
            canvas.yview_scroll(scroll_dir, "units")

        canvas.bind("<MouseWheel>", _on_mousewheel)
        
        def _bind_to_children(widget):
            widget.bind("<MouseWheel>", _on_mousewheel)
            for child in widget.winfo_children():
                _bind_to_children(child)
                
        _bind_to_children(inner_frame)

    def toggle_search(self, event):
        if self.search_frame.winfo_ismapped():
            self.search_frame.pack_forget()
            self.search_entry.delete(0, tk.END)
            self.search_query = ""
            self.search_icon.config(fg="#666666")
        else:
            self.search_frame.pack(fill="x", pady=(0, 10), after=self.thread_header)
            self.search_entry.focus_set()
            self.search_icon.config(fg="#b91c1c")
        self.load_requests(auto=False)

    def on_search_type(self, event):
        self.search_query = self.search_entry.get().strip()
        self.load_requests(auto=False)

    def toggle_archived(self, event):
        self.show_archived_only = not self.show_archived_only
        if self.show_archived_only:
            self.archive_icon.config(fg="#b91c1c")
            self.thread_header_lbl.config(text="Archived")
        else:
            self.archive_icon.config(fg="#666666")
            self.thread_header_lbl.config(text="Messages")
        
        self.active_chat_frame.pack_forget()
        self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
        self.current_chat_partner_id = None
        self.load_requests(auto=False)

    def show_role_dropdown(self, event):
        if hasattr(self, 'role_dropdown') and self.role_dropdown.winfo_exists():
            self.role_dropdown.destroy()
            return

        self.role_dropdown = tk.Toplevel(self.winfo_toplevel())
        self.role_dropdown.overrideredirect(True)
        
        trans_color = "#f4f4f9"
        self.role_dropdown.configure(bg=trans_color)
        try: self.role_dropdown.wm_attributes("-transparentcolor", trans_color)
        except Exception: pass
        self.role_dropdown.attributes("-topmost", True)

        dropdown_w, dropdown_h = 140, 140
        
        btn_x = self.btn_role_filter.winfo_rootx()
        btn_y = self.btn_role_filter.winfo_rooty()
        btn_h = self.btn_role_filter.winfo_height()
        self.role_dropdown.geometry(f"{dropdown_w}x{dropdown_h}+{btn_x}+{btn_y + btn_h + 5}")

        inner_frame = ctk.CTkFrame(self.role_dropdown, fg_color="#ffffff", bg_color=trans_color, corner_radius=10, border_width=1, border_color="#e5e5e5")
        inner_frame.pack(fill="both", expand=True)

        list_frame = tk.Frame(inner_frame, bg="#ffffff")
        list_frame.pack(fill="both", expand=True, padx=5, pady=8)

        def add_item(text, command, is_active=False):
            btn = tk.Frame(list_frame, bg="#ffffff", cursor="hand2")
            btn.pack(fill="x", pady=2)
            
            icon_text = "✓" if is_active else ""
            icon_color = "#b91c1c" if is_active else "#ffffff"
            
            icon_lbl = tk.Label(btn, text=icon_text, font=("Helvetica", 11, "bold"), bg="#ffffff", fg=icon_color, width=2, anchor="center")
            icon_lbl.pack(side="left", padx=(5, 2), pady=6)
            
            font_weight = "bold" if is_active else "normal"
            txt_color = "#111827" if is_active else "#4b5563"
            txt_lbl = tk.Label(btn, text=text, font=("Helvetica", 11, font_weight), bg="#ffffff", fg=txt_color)
            txt_lbl.pack(side="left", pady=6)

            def on_enter(e):
                btn.config(bg="#f9fafb")
                icon_lbl.config(bg="#f9fafb")
                txt_lbl.config(bg="#f9fafb")
            def on_leave(e):
                btn.config(bg="#ffffff")
                icon_lbl.config(bg="#ffffff")
                txt_lbl.config(bg="#ffffff")
            def on_click(e):
                if hasattr(self, '_role_dropdown_timer'):
                    self.after_cancel(self._role_dropdown_timer)
                self.role_dropdown.destroy()
                self.after(10, command)

            for w in (btn, icon_lbl, txt_lbl):
                w.bind("<Enter>", on_enter)
                w.bind("<Leave>", on_leave)
                w.bind("<Button-1>", on_click)

        # Populate the dropdown options
        add_item("All", lambda: self.set_role_filter("All"), is_active=(self.current_role_filter == "All"))
        tk.Frame(list_frame, bg="#f3f4f6", height=1).pack(fill="x", padx=10, pady=1)
        add_item("Donor", lambda: self.set_role_filter("Donor"), is_active=(self.current_role_filter == "Donor"))
        add_item("Recipient", lambda: self.set_role_filter("Recipient"), is_active=(self.current_role_filter == "Recipient"))

        def on_focus_out(e):
            self._role_dropdown_timer = self.after(150, lambda: self.role_dropdown.destroy() if hasattr(self, 'role_dropdown') and self.role_dropdown.winfo_exists() else None)

        self.role_dropdown.bind("<FocusOut>", on_focus_out)
        self.role_dropdown.focus_set()

    def set_role_filter(self, role):
        self.current_role_filter = role
        self.btn_role_filter.configure(text=f"{role}")
        if role == "All":
            self.btn_role_filter.configure(fg_color="#111827", text_color="#ffffff")
        else:
            self.btn_role_filter.configure(fg_color="#b91c1c", text_color="#ffffff")
        self.load_requests(auto=False)

    def toggle_unread(self):
        self.show_unread_only = not self.show_unread_only
        if self.show_unread_only:
            self.btn_unread.configure(fg_color="#111827", text_color="#ffffff", border_width=0)
        else:
            self.btn_unread.configure(fg_color="#ffffff", text_color="#111827", border_width=1, border_color="#e5e5e5")
        self.load_requests(auto=False)

    def auto_refresh(self):
        if not self.winfo_exists(): return
        self.load_requests(auto=True)
        if self.current_chat_partner_id:
            self.load_chat_history(auto=True)
            
        # FIX: Increased from 3000ms to 10000ms to drastically reduce app lag
        self.after(1000, self.auto_refresh)

    def get_blood_color(self, blood_type):
        colors = {
            "A+": "#f97316", "O+": "#ef4444", "O-": "#b91c1c",
            "AB-": "#b45309", "B+": "#fbd38d", "B-": "#d97706",
            "AB+": "#fcd34d", "A-": "#ea580c"
        }
        return colors.get(blood_type, "#ef4444")

    def get_relative_time(self, dt):
        if not dt: return ""
        import datetime
        if isinstance(dt, str):
            try: dt = datetime.datetime.strptime(dt, '%Y-%m-%d %H:%M:%S')
            except Exception: return dt 
                
        try:
            now = datetime.datetime.now()
            diff = now - dt
            seconds = diff.total_seconds()
            
            if seconds < 60: return "Just now"
            if seconds < 3600: return f"{int(seconds // 60)}m"
            if seconds < 86400: return f"{int(seconds // 3600)}h"
            if seconds < 172800: return "Yesterday"
            return dt.strftime("%b %d")
        except Exception:
            return ""

    def draw_rounded_rect(self, canvas, x1, y1, x2, y2, radius=25, **kwargs):
        points = [x1+radius, y1, x1+radius, y1, x2-radius, y1, x2-radius, y1, 
                  x2, y1, x2, y1+radius, x2, y1+radius, x2, y2-radius, 
                  x2, y2-radius, x2, y2, x2-radius, y2, x2-radius, y2, 
                  x1+radius, y2, x1+radius, y2, x1, y2, x1, y2-radius, 
                  x1, y2-radius, x1, y1+radius, x1, y1+radius, x1, y1]
        return canvas.create_polygon(points, **kwargs, smooth=True)

    def _on_entry_focus_in(self, e):
        if self.msg_entry.get() == "Type a message...":
            self.msg_entry.delete(0, tk.END)
            self.msg_entry.config(fg="#111827")

    def _on_entry_focus_out(self, e):
        if not self.msg_entry.get().strip():
            self.msg_entry.insert(0, "Type a message...")
            self.msg_entry.config(fg="#999999")

    def load_requests(self, auto=False):
        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            if not conn: return
            cursor = conn.cursor(dictionary=True)
            me = self.controller.current_user_id

            if self.show_archived_only:
                archive_condition = "AND cp.partner_id IN (SELECT partner_id FROM archived_chats WHERE user_id = %s)"
                params = (me, me, me, me, me, me, me, me, me, me, me)
            else:
                archive_condition = "AND cp.partner_id NOT IN (SELECT partner_id FROM archived_chats WHERE user_id = %s) AND cp.partner_id NOT IN (SELECT partner_id FROM deleted_conversations WHERE user_id = %s)"
                params = (me, me, me, me, me, me, me, me, me, me, me, me)

            query = f"""
                WITH ChatPartners AS (
                    SELECT receiver_id AS partner_id FROM messages WHERE sender_id = %s
                    UNION
                    SELECT sender_id AS partner_id FROM messages WHERE receiver_id = %s
                )
                SELECT 
                    cp.partner_id,
                    u.first_name AS partner_fname,
                    (SELECT nickname FROM contact_nicknames WHERE user_id = %s AND partner_id = cp.partner_id) as partner_nickname,
                    u.is_donor AS partner_is_donor,
                    u.blood_type AS partner_bt,
                    (SELECT message FROM messages 
                     WHERE (sender_id = %s AND receiver_id = cp.partner_id) 
                        OR (sender_id = cp.partner_id AND receiver_id = %s)
                     ORDER BY created_at DESC LIMIT 1) as last_msg,
                    (SELECT sender_id FROM messages 
                     WHERE (sender_id = %s AND receiver_id = cp.partner_id) 
                        OR (sender_id = cp.partner_id AND receiver_id = %s)
                     ORDER BY created_at DESC LIMIT 1) as last_msg_sender_id,
                    (SELECT created_at FROM messages 
                     WHERE (sender_id = %s AND receiver_id = cp.partner_id) 
                        OR (sender_id = cp.partner_id AND receiver_id = %s)
                     ORDER BY created_at DESC LIMIT 1) as last_msg_time,
                    (SELECT COUNT(*) FROM messages 
                     WHERE receiver_id = %s AND sender_id = cp.partner_id AND is_read = 0) as unread_count
                FROM ChatPartners cp
                JOIN users u ON cp.partner_id = u.id
                WHERE 1=1 {archive_condition}
            """
            
            cursor.execute(query, params)
            raw_requests = cursor.fetchall()
            
        except Exception as e:
            print(f"Database Error: {e}")
            return
        finally:
            if 'conn' in locals() and conn.is_connected():
                cursor.close()
                conn.close()

        current_data_hash = hash(str(raw_requests))
        if auto and self._last_req_data == current_data_hash:
            return 
        self._last_req_data = current_data_hash

        for widget in self.conv_list.winfo_children(): 
            widget.destroy()

        processed_requests = []
        for r in raw_requests:
            r['unread_count'] = r['unread_count'] or 0 
            r['sort_time'] = r['last_msg_time']
            processed_requests.append(r)

        import datetime
        min_time = datetime.datetime.min
        def safe_sort_key(item):
            t = item.get('sort_time')
            if isinstance(t, str):
                try: t = datetime.datetime.strptime(t, '%Y-%m-%d %H:%M:%S')
                except: t = min_time
            return t if t else min_time

        processed_requests.sort(key=safe_sort_key, reverse=True)

        for r in processed_requests:
            partner_id = r['partner_id']
            partner_name = r['partner_nickname'] if r['partner_nickname'] else r['partner_fname']
            partner_bt = r['partner_bt']
            partner_role = "Donor" if r['partner_is_donor'] == 1 else "Recipient"

            # Apply UI Filters
            if self.show_unread_only and r['unread_count'] == 0: continue
            if self.current_role_filter == "Donor" and r['partner_is_donor'] == 0: continue
            if self.current_role_filter == "Recipient" and r['partner_is_donor'] == 1: continue
            if self.search_query and self.search_query.lower() not in partner_name.lower(): continue

            card_bg = "#f9fafb" if partner_id == self.current_chat_partner_id else "#ffffff"
            card = tk.Frame(self.conv_list, bg=card_bg, pady=12, padx=20, cursor="hand2")
            card.pack(fill="x")
            
            avatar_bg_color = self.get_blood_color(partner_bt)
            
            list_avatar_bg = ctk.CTkFrame(card, width=46, height=46, corner_radius=23, fg_color=avatar_bg_color)
            list_avatar_bg.pack_propagate(False)
            list_avatar_bg.pack(side="left", padx=(0, 15))
            
            list_avatar_text = ctk.CTkLabel(list_avatar_bg, text=partner_bt, text_color="white", font=("Helvetica", 13, "bold"))
            list_avatar_text.place(relx=0.5, rely=0.5, anchor="center")
            
            text_container = tk.Frame(card, bg=card_bg)
            text_container.pack(side="left", fill="both", expand=True)
            
            header_frame = tk.Frame(text_container, bg=card_bg)
            header_frame.pack(fill="x")
            
            is_unread = r['unread_count'] > 0
            
            tk.Label(header_frame, text=partner_name.title(), font=("Helvetica", 11, "bold"), bg=card_bg, fg="#111827").pack(side="left")
            
            time_txt = self.get_relative_time(r['last_msg_time'])
            time_col = "#b91c1c" if is_unread else "#9ca3af"
            tk.Label(header_frame, text=time_txt, font=("Helvetica", 8, "bold" if is_unread else "normal"), fg=time_col, bg=card_bg).pack(side="right")
            
            snippet = r['last_msg'] if r['last_msg'] else "No messages yet..."
            prefix = "You: " if r['last_msg_sender_id'] == me else ""
            
            snippet_font = ("Helvetica", 10, "bold") if is_unread else ("Helvetica", 10)
            snippet_col = "#111827" if is_unread else "#6b7280"
            tk.Label(text_container, text=prefix + snippet[:32] + ("..." if len(snippet)>32 else ""), font=snippet_font, bg=card_bg, fg=snippet_col).pack(anchor="w", pady=(2,0))

            def on_click(e, pid=partner_id, pname=partner_name, prole=partner_role, pbt=partner_bt):
                self.on_thread_select(pid, pname, prole, pbt)
                
            for w in (card, list_avatar_bg, list_avatar_text, text_container, header_frame, *text_container.winfo_children(), *header_frame.winfo_children()):
                w.bind("<Button-1>", on_click)
                w.bind("<Enter>", lambda e, c=card: c.config(bg="#f9fafb") if self.current_chat_partner_id != partner_id else None)
                w.bind("<Leave>", lambda e, c=card: c.config(bg="#ffffff") if self.current_chat_partner_id != partner_id else None)

        if not self.conv_list.winfo_children():
            msg = "No archived chats." if self.show_archived_only else "No conversations found."
            tk.Label(self.conv_list, text=msg, font=("Helvetica", 11), bg="#ffffff", fg="#9ca3af").pack(pady=50)

        self.conv_canvas.update_idletasks()
        self.conv_canvas.configure(scrollregion=self.conv_canvas.bbox("all"))
        
        # FIX: Re-apply smooth scroll to the newly generated cards
        self.apply_smooth_scroll(self.conv_canvas, self.conv_list)

    def on_thread_select(self, partner_id, partner_name, partner_role, partner_bt):
        self.current_chat_partner_id = partner_id
        self.current_chat_partner_name = partner_name.title()
        self.current_partner_bt = partner_bt 
        
        self.chat_name_label.config(text=self.current_chat_partner_name)
        role_bg = "#e0f2fe" if partner_role == "Recipient" else "#ffe4e6"
        role_fg = "#0284c7" if partner_role == "Recipient" else "#e11d48"
        self.chat_role_frame.configure(fg_color=role_bg)
        self.chat_role_label.config(text=partner_role.upper(), bg=role_bg, fg=role_fg)
        
        avatar_bg_color = self.get_blood_color(partner_bt)
        self.chat_header_avatar_bg.configure(fg_color=avatar_bg_color)
        self.chat_header_avatar_text.configure(text=partner_bt)

        self.empty_frame.place_forget()
        self.active_chat_frame.pack(fill="both", expand=True)
        
        self.load_chat_history(auto=False) 
        self.load_requests(auto=False)

    # ==========================================
    # DROPDOWN, MODALS & DB ACTIONS
    # ==========================================

    def show_dropdown_menu(self, event):
        if hasattr(self, 'custom_dropdown') and self.custom_dropdown.winfo_exists():
            self.custom_dropdown.destroy()
            return

        self.custom_dropdown = tk.Toplevel(self.winfo_toplevel())
        self.custom_dropdown.overrideredirect(True)
        
        trans_color = "#f4f4f9"
        self.custom_dropdown.configure(bg=trans_color)
        try: self.custom_dropdown.wm_attributes("-transparentcolor", trans_color)
        except Exception: pass
        self.custom_dropdown.attributes("-topmost", True)

        dropdown_w, dropdown_h = 230, 280
        
        btn_x = self.dot_btn.winfo_rootx()
        btn_y = self.dot_btn.winfo_rooty()
        btn_h = self.dot_btn.winfo_height()
        self.custom_dropdown.geometry(f"{dropdown_w}x{dropdown_h}+{btn_x - dropdown_w + 30}+{btn_y + btn_h}")

        inner_frame = ctk.CTkFrame(self.custom_dropdown, fg_color="#ffffff", bg_color=trans_color, corner_radius=10, border_width=1, border_color="#e5e5e5")
        inner_frame.pack(fill="both", expand=True)

        list_frame = tk.Frame(inner_frame, bg="#ffffff")
        list_frame.pack(fill="both", expand=True, padx=5, pady=10)

        def add_item(icon, text, command, is_danger=False, add_separator=False):
            btn = tk.Frame(list_frame, bg="#ffffff", cursor="hand2")
            btn.pack(fill="x", pady=2)
            
            color = "#ef4444" if is_danger else "#4b5563"
            icon_lbl = tk.Label(btn, text=icon, font=("Segoe UI Symbol", 14), bg="#ffffff", fg=color, width=3, anchor="center")
            icon_lbl.pack(side="left", padx=(5, 5), pady=8)
            
            txt_lbl = tk.Label(btn, text=text, font=("Helvetica", 11), bg="#ffffff", fg=color)
            txt_lbl.pack(side="left", pady=8)

            def on_enter(e):
                btn.config(bg="#f9fafb")
                icon_lbl.config(bg="#f9fafb")
                txt_lbl.config(bg="#f9fafb")
            def on_leave(e):
                btn.config(bg="#ffffff")
                icon_lbl.config(bg="#ffffff")
                txt_lbl.config(bg="#ffffff")
            def on_click(e):
                if hasattr(self, '_dropdown_timer'):
                    self.after_cancel(self._dropdown_timer)
                self.custom_dropdown.destroy()
                self.after(10, command)

            for w in (btn, icon_lbl, txt_lbl):
                w.bind("<Enter>", on_enter)
                w.bind("<Leave>", on_leave)
                w.bind("<Button-1>", on_click)
                
            if add_separator:
                tk.Frame(list_frame, bg="#f3f4f6", height=1).pack(fill="x", padx=10, pady=2)

        add_item("♥", "Request Donation", self.handle_donation_request)
        add_item("✎", "Set nickname", self.set_nickname_action)
        
        if self.show_archived_only:
            add_item("🗃", "Unarchive chat", self.unarchive_chat_action, add_separator=True)
        else:
            add_item("🗃", "Archive chat", self.archive_chat_action, add_separator=True)
            
        add_item("🗑", "Delete chat", self.delete_chat_action, is_danger=True)
        add_item("⚑", "Report", self.report_chat_action, is_danger=True)

        def on_focus_out(e):
            self._dropdown_timer = self.after(150, lambda: self.custom_dropdown.destroy() if self.custom_dropdown.winfo_exists() else None)

        self.custom_dropdown.bind("<FocusOut>", on_focus_out)
        self.custom_dropdown.focus_set()

    def open_action_modal(self, title, message, confirm_text, confirm_cmd, is_input=False, is_danger=False, cancel_text="Cancel", cancel_cmd=None):
        root = self.winfo_toplevel()
        root.update() 
        
        overlay = tk.Toplevel(root)
        self.active_overlay = overlay 
        overlay.configure(bg="black")
        overlay.attributes('-alpha', 0.6)
        overlay.overrideredirect(True)
        overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
        
        modal = tk.Toplevel(root)
        self.modal = modal 
        modal.overrideredirect(True)
        modal.transient(overlay)
        modal.attributes('-topmost', True)
        
        trans_color = "#808080" 
        modal.configure(bg=trans_color)
        try: modal.wm_attributes("-transparentcolor", trans_color)
        except Exception: pass 

        modal_w, modal_h = 420, 280 if is_input else 240
        m_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
        m_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
        modal.geometry(f"{modal_w}x{modal_h}+{m_x}+{m_y}")

        inner = ctk.CTkFrame(modal, fg_color="#ffffff", bg_color=trans_color, corner_radius=20)
        inner.pack(fill="both", expand=True, padx=5, pady=5)

        header_frame = tk.Frame(inner, bg="#ffffff")
        header_frame.pack(fill="x", padx=25, pady=(25, 10))
        
        title_color = "#ef4444" if is_danger else "#b91c1c"
        tk.Label(header_frame, text=title, font=("Helvetica", 16, "bold"), bg="#ffffff", fg=title_color).pack(side="left")
        
        close_btn = tk.Button(header_frame, text="✕", font=("Helvetica", 14), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#f3f4f6", cursor="hand2", command=self.close_modal)
        close_btn.pack(side="right")

        info_frame = tk.Frame(inner, bg="#ffffff")
        info_frame.pack(fill="x", padx=25, pady=5)
        tk.Label(info_frame, text=message, font=("Helvetica", 11), bg="#ffffff", fg="#4b5563", wraplength=370, justify="left").pack(anchor="w")

        self.modal_input_var = tk.StringVar()
        if is_input:
            input_frame = tk.Frame(inner, bg="#ffffff", pady=15, padx=25)
            input_frame.pack(fill="x")
            
            entry_bg = ctk.CTkFrame(input_frame, fg_color="#f9fafb", corner_radius=8, border_width=1, border_color="#d1d5db")
            entry_bg.pack(fill="x", expand=True)
            
            entry = tk.Entry(entry_bg, font=("Helvetica", 12), bg="#f9fafb", bd=0, highlightthickness=0, fg="#111827", textvariable=self.modal_input_var)
            entry.pack(fill="x", expand=True, padx=15, pady=12)
            entry.focus_set()

        btn_frame = tk.Frame(inner, bg="#ffffff")
        btn_frame.pack(fill="x", padx=25, pady=(0, 25), side="bottom")
        
        confirm_bg = "#ef4444" if is_danger else "#e10000"
        confirm_hover = "#dc2626" if is_danger else "#cc0000"
        
        send_btn = ctk.CTkButton(btn_frame, text=confirm_text, font=("Helvetica", 12, "bold"), 
                                fg_color=confirm_bg, hover_color=confirm_hover, text_color="#ffffff", 
                                corner_radius=8, height=40, command=confirm_cmd)
        send_btn.pack(side="right")

        actual_cancel_cmd = cancel_cmd if cancel_cmd else self.close_modal
        cancel_btn = ctk.CTkButton(btn_frame, text=cancel_text, font=("Helvetica", 12, "bold"), 
                                  fg_color="#ffffff", text_color="#4b5563", border_width=1, border_color="#d1d5db", 
                                  hover_color="#f9fafb", corner_radius=8, height=40, command=actual_cancel_cmd)
        cancel_btn.pack(side="right", padx=(0, 12))

        def sync_windows(e=None):
            if e and e.widget != root: return
            overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
            new_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
            new_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
            modal.geometry(f"{modal_w}x{modal_h}+{new_x}+{new_y}")
            
        self.sync_id = root.bind("<Configure>", sync_windows, add="+")

        def restore_focus(e):
            if e.widget == root:
                if overlay.winfo_exists(): overlay.lift()
                if modal.winfo_exists(): modal.lift()
        self.focus_id = root.bind("<FocusIn>", restore_focus, add="+")

        def final_show():
            if overlay.winfo_exists(): overlay.lift()
            if modal.winfo_exists():
                modal.lift()
                modal.focus_force()
                modal.grab_set()
            
        root.after(10, final_show)

    def handle_donation_request(self):
        from db_helper import get_db_connection
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT is_donor FROM users WHERE id = %s", (self.controller.current_user_id,))
        me_data = cursor.fetchone()
        conn.close()

        if me_data and me_data['is_donor'] == 1:
            import tkinter.messagebox as messagebox
            messagebox.showinfo("Restricted", "As a registered Donor, you cannot request blood donations.")
        else:
            self.open_request_modal()

    def set_nickname_action(self):
        if not self.current_chat_partner_id: return
        
        def on_confirm():
            nickname = self.modal_input_var.get().strip()
            if nickname:
                from db_helper import get_db_connection
                conn = get_db_connection()
                if conn:
                    try:
                        cursor = conn.cursor()
                        query = """
                            INSERT INTO contact_nicknames (user_id, partner_id, nickname)
                            VALUES (%s, %s, %s)
                            ON DUPLICATE KEY UPDATE nickname = VALUES(nickname)
                        """
                        cursor.execute(query, (self.controller.current_user_id, self.current_chat_partner_id, nickname))
                        conn.commit()
                        
                        self.current_chat_partner_name = nickname.title()
                        self.chat_name_label.config(text=self.current_chat_partner_name)
                        
                        self.close_modal()
                        self.load_requests(auto=False) 
                    except Exception as e:
                        print(e)
                    finally:
                        cursor.close()
                        conn.close()
            else:
                self.close_modal()

        def on_reset():
            from db_helper import get_db_connection
            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("DELETE FROM contact_nicknames WHERE user_id = %s AND partner_id = %s", 
                                   (self.controller.current_user_id, self.current_chat_partner_id))
                    
                    cursor.execute("SELECT first_name FROM users WHERE id = %s", (self.current_chat_partner_id,))
                    user = cursor.fetchone()
                    
                    if user:
                        self.current_chat_partner_name = user['first_name'].title()
                        self.chat_name_label.config(text=self.current_chat_partner_name)
                        
                    conn.commit()
                    self.close_modal()
                    self.load_requests(auto=False)
                except Exception as e:
                    print(e)
                finally:
                    cursor.close()
                    conn.close()
            else:
                self.close_modal()

        self.open_action_modal(
            title="Set Nickname", 
            message=f"Set a custom nickname for {self.current_chat_partner_name}:", 
            confirm_text="Save", 
            confirm_cmd=on_confirm, 
            is_input=True,
            cancel_text="Reset",
            cancel_cmd=on_reset
        )

    def archive_chat_action(self):
        if not self.current_chat_partner_id: return
        
        def on_confirm():
            from db_helper import get_db_connection
            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor()
                    query = "INSERT IGNORE INTO archived_chats (user_id, partner_id) VALUES (%s, %s)"
                    cursor.execute(query, (self.controller.current_user_id, self.current_chat_partner_id))
                    conn.commit()
                    self.close_modal()
                    
                    self.active_chat_frame.pack_forget()
                    self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
                    self.current_chat_partner_id = None
                    self.load_requests(auto=False)
                except Exception as e:
                    print(e)
                finally:
                    cursor.close()
                    conn.close()

        self.open_action_modal(
            title="Archive Chat", 
            message="Are you sure you want to archive this chat? It will be hidden from your main inbox.", 
            confirm_text="Archive", 
            confirm_cmd=on_confirm
        )
        
    def unarchive_chat_action(self):
        if not self.current_chat_partner_id: return
        
        def on_confirm():
            from db_helper import get_db_connection
            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor()
                    query = "DELETE FROM archived_chats WHERE user_id = %s AND partner_id = %s"
                    cursor.execute(query, (self.controller.current_user_id, self.current_chat_partner_id))
                    conn.commit()
                    self.close_modal()
                    
                    self.active_chat_frame.pack_forget()
                    self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
                    self.current_chat_partner_id = None
                    self.load_requests(auto=False)
                except Exception as e:
                    print(e)
                finally:
                    cursor.close()
                    conn.close()

        self.open_action_modal(
            title="Unarchive Chat", 
            message="Restore this chat back to your main inbox?", 
            confirm_text="Unarchive", 
            confirm_cmd=on_confirm
        )

    def delete_chat_action(self):
        if not self.current_chat_partner_id: return
        
        def on_confirm():
            from db_helper import get_db_connection
            conn = get_db_connection()
            if conn:
                try:
                    cursor = conn.cursor()
                    query = "INSERT IGNORE INTO deleted_conversations (user_id, partner_id) VALUES (%s, %s)"
                    cursor.execute(query, (self.controller.current_user_id, self.current_chat_partner_id))
                    conn.commit()
                    self.close_modal()
                    
                    self.active_chat_frame.pack_forget()
                    self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
                    self.current_chat_partner_id = None
                    self.load_requests(auto=False)
                except Exception as e:
                    print(e)
                finally:
                    cursor.close()
                    conn.close()

        self.open_action_modal(
            title="Delete Chat", 
            message="Permanently delete this chat history? This action cannot be undone.", 
            confirm_text="Delete", 
            confirm_cmd=on_confirm,
            is_danger=True
        )

    def report_chat_action(self):
        if not self.current_chat_partner_id: return
        if hasattr(self, 'active_overlay') and self.active_overlay and self.active_overlay.winfo_exists(): return
            
        root = self.winfo_toplevel()
        root.update_idletasks() 
        
        overlay = tk.Toplevel(root)
        self.active_overlay = overlay 
        overlay.configure(bg="black")
        overlay.attributes('-alpha', 0.6)
        overlay.overrideredirect(True)
        overlay.transient(root) 
        overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
        
        modal = tk.Toplevel(root)
        self.modal = modal 
        modal.overrideredirect(True)
        modal.transient(root) 
        
        trans_color = "#808080" 
        modal.configure(bg=trans_color)
        try: modal.wm_attributes("-transparentcolor", trans_color)
        except Exception: pass 

        modal_w, modal_h = 440, 440
        m_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
        m_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
        modal.geometry(f"{modal_w}x{modal_h}+{m_x}+{m_y}")

        inner = ctk.CTkFrame(modal, fg_color="#ffffff", bg_color=trans_color, corner_radius=12)
        inner.pack(fill="both", expand=True, padx=5, pady=5)

        header_frame = tk.Frame(inner, bg="#ffffff")
        header_frame.pack(fill="x", padx=25, pady=(20, 10))
        tk.Label(header_frame, text="Report User", font=("Helvetica", 16, "bold"), bg="#ffffff", fg="#333333").pack(side="left")
        close_btn = tk.Button(header_frame, text="✕", font=("Helvetica", 14), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#f3f4f6", cursor="hand2", command=self.close_modal)
        close_btn.pack(side="right")
        
        tk.Frame(inner, bg="#e5e5e5", height=1).pack(fill="x", padx=25, pady=(0, 15))

        sub_frame = tk.Frame(inner, bg="#ffffff")
        sub_frame.pack(fill="x", padx=25)
        tk.Label(sub_frame, text="Please select a reason for reporting ", font=("Helvetica", 11), bg="#ffffff", fg="#6b7280").pack(side="left")
        tk.Label(sub_frame, text=f"{self.current_chat_partner_name}.", font=("Helvetica", 11, "bold"), bg="#ffffff", fg="#333333").pack(side="left")

        tk.Label(inner, text="Reason", font=("Helvetica", 10, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w", padx=25, pady=(20, 5))
        
        self.report_reason_var = tk.StringVar(modal, value="Select a reason...")
        reason_options = ["Select a reason...", "Harassment or Bullying", "Spam", "Inappropriate Content", "Fake Profile / Identity Theft", "Other"]
        
        dropdown_wrapper = ctk.CTkFrame(inner, fg_color="#ffffff", corner_radius=6, border_width=1, border_color="#cccccc", height=38, cursor="hand2")
        dropdown_wrapper.pack(fill="x", padx=25)
        dropdown_wrapper.pack_propagate(False)

        current_val_lbl = tk.Label(dropdown_wrapper, textvariable=self.report_reason_var, font=("Helvetica", 11), bg="#ffffff", fg="#333333", cursor="hand2")
        current_val_lbl.pack(side="left", padx=10)

        arrow_lbl = tk.Label(dropdown_wrapper, text="▼", font=("Helvetica", 9), bg="#ffffff", fg="#333333", cursor="hand2")
        arrow_lbl.pack(side="right", padx=10)

        list_frame = tk.Frame(inner, bg="#cccccc")
        inner_list = tk.Frame(list_frame, bg="#ffffff")
        inner_list.pack(fill="both", expand=True, padx=1, pady=1)

        for opt in reason_options:
            btn = tk.Label(inner_list, text=opt, font=("Helvetica", 11), bg="#ffffff", fg="#333333", anchor="w", padx=12, pady=8, cursor="hand2")
            btn.pack(fill="x")
            
            if opt == "Select a reason...":
                btn.config(fg="#9ca3af")

            def on_enter(e, b=btn): b.config(bg="#e5e5e5") 
            def on_leave(e, b=btn): b.config(bg="#ffffff")
            def on_click(e, v=opt):
                self.report_reason_var.set(v)
                list_frame.place_forget() 
                self.report_desc_box.focus_set() 

            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)
            btn.bind("<Button-1>", on_click)

        def toggle_dropdown(e=None):
            if list_frame.winfo_ismapped():
                list_frame.place_forget()
            else:
                x = dropdown_wrapper.winfo_x()
                y = dropdown_wrapper.winfo_y() + dropdown_wrapper.winfo_height()
                w = dropdown_wrapper.winfo_width()
                h = (len(reason_options) * 36) + 2
                
                list_frame.place(x=x, y=y, width=w, height=h)
                list_frame.lift() 

        dropdown_wrapper.bind("<Button-1>", toggle_dropdown)
        current_val_lbl.bind("<Button-1>", toggle_dropdown)
        arrow_lbl.bind("<Button-1>", toggle_dropdown)

        tk.Label(inner, text="Description (Optional)", font=("Helvetica", 10, "bold"), bg="#ffffff", fg="#111827").pack(anchor="w", padx=25, pady=(15, 5))
        
        desc_frame = ctk.CTkFrame(inner, fg_color="#ffffff", corner_radius=6, border_width=1, border_color="#cccccc")
        desc_frame.pack(fill="both", expand=True, padx=25, pady=(0, 25))
        
        self.report_desc_box = tk.Text(desc_frame, font=("Helvetica", 11), fg="#9ca3af", bg="#ffffff", relief="flat", padx=10, pady=10, height=4)
        self.report_desc_box.pack(fill="both", expand=True, padx=2, pady=2)
        self.report_desc_box.insert("1.0", "Provide more details...")

        def on_desc_focus_in(e):
            list_frame.place_forget() 
            if self.report_desc_box.get("1.0", "end-1c") == "Provide more details...":
                self.report_desc_box.delete("1.0", "end")
                self.report_desc_box.config(fg="#333333") 
                
        def on_desc_focus_out(e):
            if not self.report_desc_box.get("1.0", "end-1c").strip():
                self.report_desc_box.insert("1.0", "Provide more details...")
                self.report_desc_box.config(fg="#9ca3af") 
                
        self.report_desc_box.bind("<FocusIn>", on_desc_focus_in)
        self.report_desc_box.bind("<FocusOut>", on_desc_focus_out)

        btn_frame = tk.Frame(inner, bg="#ffffff")
        btn_frame.pack(fill="x", padx=25, pady=(0, 25), side="bottom")
        
        inner.bind("<Button-1>", lambda e: list_frame.place_forget() if e.widget not in [dropdown_wrapper, current_val_lbl, arrow_lbl] and e.widget.master != inner_list else None)
        header_frame.bind("<Button-1>", lambda e: list_frame.place_forget())
        sub_frame.bind("<Button-1>", lambda e: list_frame.place_forget())

        report_btn = ctk.CTkButton(btn_frame, text="Report", font=("Helvetica", 12, "bold"), 
                              fg_color="#e14f44", hover_color="#c83d34", text_color="#ffffff", 
                              corner_radius=6, height=38, width=100, command=self.submit_report)
        report_btn.pack(side="right")

        cancel_btn = ctk.CTkButton(btn_frame, text="Cancel", font=("Helvetica", 12, "bold"), 
                              fg_color="#ffffff", text_color="#333333", hover_color="#f9fafb", 
                              border_width=1, border_color="#cccccc", corner_radius=6, height=38, width=100, command=self.close_modal)
        cancel_btn.pack(side="right", padx=(0, 10))

        def sync_windows(e=None):
            if e and e.widget != root: return
            if overlay.winfo_exists():
                overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
            if modal.winfo_exists():
                new_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
                new_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
                modal.geometry(f"{modal_w}x{modal_h}+{new_x}+{new_y}")
            
        self.sync_id = root.bind("<Configure>", sync_windows, add="+")

        def restore_focus(e):
            if e.widget == root:
                if overlay.winfo_exists(): overlay.lift()
                if modal.winfo_exists(): modal.lift()
        self.focus_id = root.bind("<FocusIn>", restore_focus, add="+")

        def final_show():
            if overlay.winfo_exists(): overlay.lift()
            if modal.winfo_exists():
                modal.lift()
                modal.focus_force()
                modal.grab_set() 
            
        root.after(50, final_show)
        
    def submit_report(self):
        reason = self.report_reason_var.get()
        import tkinter.messagebox as messagebox
        
        if reason == "Select a reason...":
            messagebox.showwarning("Incomplete", "Please select a reason for reporting.", parent=self.modal)
            
            if hasattr(self, 'active_overlay') and self.active_overlay.winfo_exists():
                self.active_overlay.lift()
                
            if hasattr(self, 'modal') and self.modal.winfo_exists():
                self.modal.lift()
                self.modal.focus_force()
                self.modal.grab_set()
            return
            
        desc = self.report_desc_box.get("1.0", "end-1c").strip()
        if desc == "Provide more details...":
            desc = ""
            
        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                query_report = """
                    INSERT INTO user_reports (reporter_id, reported_user_id, reason, description, status, created_at)
                    VALUES (%s, %s, %s, %s, 'pending', NOW())
                """
                query_archive = "INSERT IGNORE INTO archived_chats (user_id, partner_id) VALUES (%s, %s)"
                query_log = "INSERT INTO activity_logs (user_id, action, details, ip_address) VALUES (%s, %s, %s, %s)"
                
                cursor.execute(query_archive, (self.controller.current_user_id, self.current_chat_partner_id))
                cursor.execute(query_report, (self.controller.current_user_id, self.current_chat_partner_id, reason, desc))
                cursor.execute(query_log, (self.controller.current_user_id, 'REPORT_USER', f'Reported user {self.current_chat_partner_id}', '127.0.0.1'))

                conn.commit()
                cursor.close()
                conn.close()
                
                self.close_modal()
                
                self.active_chat_frame.pack_forget()
                self.empty_frame.place(relx=0.5, rely=0.5, anchor="center")
                self.current_chat_partner_id = None
                self.load_requests(auto=False)
                
                messagebox.showinfo("Report Submitted", "Thank you. The user has been reported and the chat is archived.")
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to submit report: {e}", parent=self.modal)
            print(f"Database Error: {e}")
        
    def open_request_modal(self):            
        root = self.winfo_toplevel()
        root.update() 
        
        overlay = tk.Toplevel(root)
        self.active_overlay = overlay 
        overlay.configure(bg="black")
        overlay.attributes('-alpha', 0.6)
        overlay.overrideredirect(True)
        overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
        
        modal = tk.Toplevel(root)
        self.modal = modal 
        modal.overrideredirect(True)
        modal.transient(overlay)
        modal.attributes('-topmost', True)
        
        trans_color = "#808080" 
        modal.configure(bg=trans_color)
        try: modal.wm_attributes("-transparentcolor", trans_color)
        except Exception: pass 

        modal_w, modal_h = 440, 420
        m_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
        m_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
        modal.geometry(f"{modal_w}x{modal_h}+{m_x}+{m_y}")

        inner = ctk.CTkFrame(modal, fg_color="#ffffff", bg_color=trans_color, corner_radius=20)
        inner.pack(fill="both", expand=True, padx=5, pady=5)

        header_frame = tk.Frame(inner, bg="#ffffff")
        header_frame.pack(fill="x", padx=25, pady=(25, 10))
        tk.Label(header_frame, text="Request Donation", font=("Helvetica", 18, "bold"), bg="#ffffff", fg="#111827").pack(side="left")
        close_btn = tk.Button(header_frame, text="✕", font=("Helvetica", 14), bg="#ffffff", fg="#9ca3af", bd=0, activebackground="#f3f4f6", cursor="hand2", command=self.close_modal)
        close_btn.pack(side="right")
        
        tk.Frame(inner, bg="#f3f4f6", height=1).pack(fill="x", padx=25, pady=(0, 15))

        info_frame = tk.Frame(inner, bg="#ffffff")
        info_frame.pack(fill="x", padx=25, pady=5)
        tk.Label(info_frame, text=f"Sending request to: ", font=("Helvetica", 11), bg="#ffffff", fg="#6b7280").pack(side="left")
        tk.Label(info_frame, text=self.current_chat_partner_name, font=("Helvetica", 11, "bold"), bg="#ffffff", fg="#111827").pack(side="left")

        tk.Label(inner, text="Additional Notes (Optional)", font=("Helvetica", 11, "bold"), bg="#ffffff", fg="#374151").pack(anchor="w", padx=25, pady=(20, 8))

        text_frame = ctk.CTkFrame(inner, fg_color="#f9fafb", corner_radius=8, border_width=1, border_color="#d1d5db")
        text_frame.pack(fill="both", expand=True, padx=25, pady=(0, 25))
        
        self.req_msg_box = tk.Text(text_frame, font=("Helvetica", 11), fg="#9ca3af", bg="#f9fafb", relief="flat", padx=12, pady=12, height=5)
        self.req_msg_box.pack(fill="both", expand=True, padx=2, pady=2)
        self.req_msg_box.insert("1.0", "Type your message here...") 

        def on_req_focus_in(e):
            if self.req_msg_box.get("1.0", "end-1c") == "Type your message here...":
                self.req_msg_box.delete("1.0", "end")
                self.req_msg_box.config(fg="#111827") 
                
        def on_req_focus_out(e):
            if not self.req_msg_box.get("1.0", "end-1c").strip():
                self.req_msg_box.insert("1.0", "Type your message here...")
                self.req_msg_box.config(fg="#9ca3af") 
                
        self.req_msg_box.bind("<FocusIn>", on_req_focus_in)
        self.req_msg_box.bind("<FocusOut>", on_req_focus_out)

        btn_frame = tk.Frame(inner, bg="#ffffff")
        btn_frame.pack(fill="x", padx=25, pady=(0, 25), side="bottom")
        
        send_btn = ctk.CTkButton(btn_frame, text="Send Request", font=("Helvetica", 12, "bold"), 
                              fg_color="#111827", hover_color="#374151", text_color="#ffffff", 
                              corner_radius=8, height=42, width=120, command=self.submit_request)
        send_btn.pack(side="right")

        cancel_btn = ctk.CTkButton(btn_frame, text="Cancel", font=("Helvetica", 12, "bold"), 
                              fg_color="#ffffff", text_color="#374151", hover_color="#f9fafb", 
                              border_width=1, border_color="#d1d5db", corner_radius=8, height=42, width=100, command=self.close_modal)
        cancel_btn.pack(side="right", padx=(0, 12))

        def sync_windows(e=None):
            if e and e.widget != root: return
            overlay.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
            new_x = root.winfo_rootx() + (root.winfo_width() // 2) - (modal_w // 2)
            new_y = root.winfo_rooty() + (root.winfo_height() // 2) - (modal_h // 2)
            modal.geometry(f"{modal_w}x{modal_h}+{new_x}+{new_y}")
            
        self.sync_id = root.bind("<Configure>", sync_windows, add="+")

        def restore_focus(e):
            if e.widget == root:
                if overlay.winfo_exists(): overlay.lift()
                if modal.winfo_exists(): modal.lift()
        self.focus_id = root.bind("<FocusIn>", restore_focus, add="+")

        def final_show():
            if overlay.winfo_exists(): overlay.lift()
            if modal.winfo_exists():
                modal.lift()
                modal.focus_force()
                modal.grab_set()
            
        root.after(10, final_show)

    def close_modal(self):
        if hasattr(self, 'sync_id'):
            self.winfo_toplevel().unbind("<Configure>", self.sync_id)
            
        if hasattr(self, 'focus_id'):
            self.winfo_toplevel().unbind("<FocusIn>", self.focus_id)
        
        if hasattr(self, 'modal') and self.modal.winfo_exists():
            self.modal.grab_release()
            self.modal.destroy()
        if hasattr(self, 'active_overlay') and self.active_overlay.winfo_exists():
            self.active_overlay.destroy()

    def submit_request(self):
        message_text = self.req_msg_box.get("1.0", "end-1c").strip()
        final_message = message_text if message_text and message_text != "Type your message here..." else "Pengeng dugo"
        
        requester_id = self.controller.current_user_id
        donor_id = self.current_chat_partner_id
        
        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("""
                INSERT INTO chat_requests (requester_id, donor_id, status, notes, created_at) 
                VALUES (%s, %s, 'Pending', %s, NOW())
            """, (requester_id, donor_id, final_message))
            
            conn.commit()
            self.close_modal()
            self.load_chat_history(auto=False)
            import tkinter.messagebox as messagebox
            messagebox.showinfo("Success", "Request sent.")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            if 'conn' in locals() and conn.is_connected():
                cursor.close()
                conn.close()

    def handle_request_action(self, request_id, action="accept"):
        me = self.controller.current_user_id
        
        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            
            cursor.execute("SELECT status, requester_id, donor_id FROM chat_requests WHERE id = %s", (request_id,))
            req = cursor.fetchone()
            if not req: return

            import tkinter.messagebox as messagebox

            if action == "accept":
                cursor.execute("""
                    SELECT COUNT(*) as active_count FROM chat_requests 
                    WHERE donor_id = %s AND status = 'Ongoing'
                """, (me,))
                if cursor.fetchone()['active_count'] > 0:
                    messagebox.showerror("Action Denied", "You cannot accept this request because you already have an active ongoing donation.")
                    return
                    
                cursor.execute("UPDATE chat_requests SET status = 'Ongoing' WHERE id = %s", (request_id,))
                conn.commit()
                messagebox.showinfo("Accepted", "You have accepted the donation request.")
                
            elif action == "decline":
                cursor.execute("UPDATE chat_requests SET status = 'Declined' WHERE id = %s", (request_id,))
                conn.commit()
                
            elif action == "cancel":
                cursor.execute("UPDATE chat_requests SET status = 'Cancelled' WHERE id = %s", (request_id,))
                conn.commit()
                
            elif action == "complete":
                if me == req['requester_id']:
                    cursor.execute("UPDATE chat_requests SET requester_completed = 1 WHERE id = %s", (request_id,))
                else:
                    cursor.execute("UPDATE chat_requests SET donor_completed = 1 WHERE id = %s", (request_id,))
                conn.commit()
                
                cursor.execute("SELECT requester_completed, donor_completed FROM chat_requests WHERE id = %s", (request_id,))
                check = cursor.fetchone()
                
                if check['requester_completed'] == 1 and check['donor_completed'] == 1:
                    cursor.execute("UPDATE chat_requests SET status = 'Completed' WHERE id = %s", (request_id,))
                    conn.commit()
                    messagebox.showinfo("Success", "Donation successfully completed by both parties!")

            self.load_chat_history(auto=False)
            
        except Exception as e:
            print(f"Error acting on request: {e}")
        finally:
            if 'conn' in locals() and conn.is_connected():
                cursor.close()
                conn.close()

    # ==========================================
    # CHAT RENDERING & BANNER UPDATE
    # ==========================================

    def update_notification_banner(self, latest_req):
        for widget in self.request_notif_wrapper.winfo_children():
            widget.destroy()

        if not latest_req:
            return

        req_id = latest_req['id']
        status = latest_req['status'].lower() 
        requester_id = latest_req['requester_id']
        notes = latest_req.get('notes') if latest_req.get('notes') else "No additional notes provided."
        created_at = latest_req.get('created_at', None)

        req_comp = latest_req.get('requester_completed', 0)
        don_comp = latest_req.get('donor_completed', 0)
        
        me = self.controller.current_user_id
        is_requester = (me == requester_id)

        if status not in ['pending', 'ongoing']:
            return 

        self.request_notif_frame = ctk.CTkFrame(
            self.request_notif_wrapper,
            fg_color="white",
            border_width=1,
            border_color="#e5e5e5",
            corner_radius=10
        )
        self.request_notif_frame.pack(fill="x", padx=20, pady=(10, 0))

        self.request_notif_frame.columnconfigure(1, weight=1)

        icon_label = ctk.CTkLabel(self.request_notif_frame, text="👤", font=("Arial", 36), text_color="#c62828")
        icon_label.grid(row=0, column=0, rowspan=3, padx=15, pady=15, sticky="n")

        req_name = self.current_chat_partner_name if not is_requester else "You"
        title_text = f"A new Chat Request from {req_name} is appealing to your kindness!" if not is_requester else f"Your Chat Request to {self.current_chat_partner_name}."

        title_lbl = ctk.CTkLabel(self.request_notif_frame, text=title_text, 
                                 font=ctk.CTkFont(size=14, weight="bold"), text_color="black")
        title_lbl.grid(row=0, column=1, sticky="w", padx=10, pady=(15, 0))

        if created_at:
            import datetime
            if isinstance(created_at, str):
                try: created_at = datetime.datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                except Exception: pass
            date_str = created_at.strftime("%B %d, %Y - %I:%M %p") if isinstance(created_at, datetime.datetime) else str(created_at)
        else:
            date_str = "Unknown Date"

        date_lbl = ctk.CTkLabel(self.request_notif_frame, text=f"Sent on: {date_str}", 
                                font=ctk.CTkFont(size=12), text_color="gray")
        date_lbl.grid(row=1, column=1, sticky="w", padx=10)

        note_lbl = ctk.CTkLabel(self.request_notif_frame, text=f"Note: {notes}", 
                                font=ctk.CTkFont(size=12, slant="italic"), text_color="#555555", 
                                wraplength=450, justify="left")
        note_lbl.grid(row=2, column=1, sticky="w", padx=10, pady=(5, 15))

        action_frame = ctk.CTkFrame(self.request_notif_frame, fg_color="transparent")
        action_frame.grid(row=0, column=2, rowspan=3, padx=20, pady=15, sticky="e")

        if status == "pending":
            if not is_requester:
                btn_accept = ctk.CTkButton(action_frame, text="Accept", fg_color="#2e7d32", hover_color="#1b5e20", 
                                           width=90, text_color="white", font=ctk.CTkFont(weight="bold"),
                                           command=lambda r=req_id: self.handle_request_action(r, "accept"))
                btn_accept.pack(side="left", padx=5)

                btn_decline = ctk.CTkButton(action_frame, text="Decline", fg_color="transparent", 
                                            border_width=1, text_color="#c62828", border_color="#c62828", 
                                            hover_color="#ffebee", width=90, font=ctk.CTkFont(weight="bold"),
                                            command=lambda r=req_id: self.handle_request_action(r, "decline"))
                btn_decline.pack(side="left", padx=5)
            else:
                btn_cancel = ctk.CTkButton(action_frame, text="Cancel Request", fg_color="transparent", 
                                            border_width=1, text_color="#374151", border_color="#d1d5db", 
                                            hover_color="#f3f4f6", width=120, font=ctk.CTkFont(weight="bold"),
                                            command=lambda r=req_id: self.handle_request_action(r, "cancel"))
                btn_cancel.pack(side="right")
                
        elif status == "ongoing":
            lbl_status = ctk.CTkLabel(action_frame, text="Accepted", text_color="#2e7d32", font=ctk.CTkFont(weight="bold", size=14))
            lbl_status.pack(pady=5)
            
            has_completed = (is_requester and req_comp) or (not is_requester and don_comp)
            btn_sub_frame = ctk.CTkFrame(action_frame, fg_color="transparent")
            btn_sub_frame.pack()
            
            if has_completed:
                wait_lbl = tk.Label(btn_sub_frame, text="Waiting for partner...", font=("Helvetica", 9, "italic"), bg="#ffffff", fg="#6b7280")
                wait_lbl.pack()
            else:
                complete_btn = ctk.CTkButton(btn_sub_frame, text="Complete", width=80, height=25, fg_color="#16a34a", hover_color="#15803d", text_color="white", font=("Helvetica", 10, "bold"), command=lambda r=req_id: self.handle_request_action(r, "complete"))
                complete_btn.pack(side="left", padx=2)
                
                cancel_btn = ctk.CTkButton(btn_sub_frame, text="Cancel", width=60, height=25, fg_color="transparent", text_color="#374151", border_width=1, border_color="#d1d5db", hover_color="#f3f4f6", font=("Helvetica", 10, "bold"), command=lambda r=req_id: self.handle_request_action(r, "cancel"))
                cancel_btn.pack(side="left", padx=2)

    def load_chat_history(self, auto=False):
        if not self.current_chat_partner_id: return
        
        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            me = self.controller.current_user_id
            partner = self.current_chat_partner_id
            
            cursor.execute("""
                SELECT sender_id, message, created_at, is_read 
                FROM messages 
                WHERE (sender_id = %s AND receiver_id = %s) OR (sender_id = %s AND receiver_id = %s)
                ORDER BY created_at ASC
            """, (me, partner, partner, me))
            messages = cursor.fetchall()
            
            has_unread = any(m['is_read'] == 0 for m in messages if m['sender_id'] == partner)
            if has_unread:
                cursor.execute("UPDATE messages SET is_read = 1 WHERE sender_id = %s AND receiver_id = %s AND is_read = 0", (partner, me))
                conn.commit()
                for m in messages:
                    if m['sender_id'] == partner: m['is_read'] = 1
                    
            cursor.execute("""
                SELECT id, status, requester_id, donor_id, requester_completed, donor_completed, notes, created_at
                FROM chat_requests 
                WHERE (requester_id = %s AND donor_id = %s) OR (requester_id = %s AND donor_id = %s) 
                ORDER BY created_at DESC LIMIT 1
            """, (me, partner, partner, me))
            latest_req = cursor.fetchone()
            
        except Exception as e:
            print(f"Database Error: {e}")
            return
        finally:
            if 'conn' in locals() and conn.is_connected():
                cursor.close()
                conn.close()

        current_chat_hash = hash(str(messages) + str(latest_req))
        if auto and self._last_chat_data == current_chat_hash:
            return
        self._last_chat_data = current_chat_hash

        self.update_notification_banner(latest_req)

        for widget in self.chat_inner_frame.winfo_children(): widget.destroy()

        last_date = None
        for msg in messages:
            msg_dt = msg.get('created_at')
            import datetime
            if isinstance(msg_dt, str):
                try: msg_dt = datetime.datetime.strptime(msg_dt, '%Y-%m-%d %H:%M:%S')
                except Exception: pass
                
            msg_date = msg_dt.strftime("%b %d, %Y") if isinstance(msg_dt, datetime.datetime) else "Today"
            
            if msg_date != last_date:
                date_row = tk.Frame(self.chat_inner_frame, bg="#ffffff")
                date_row.pack(fill="x", pady=15)
                tk.Label(date_row, text=msg_date, font=("Helvetica", 9), fg="#9ca3af", bg="#ffffff").pack()
                last_date = msg_date

            is_me = msg['sender_id'] == me
            raw_message = msg['message']

            row = tk.Frame(self.chat_inner_frame, bg="#ffffff")
            row.pack(fill="x", pady=4, padx=30)

            if is_me:
                bubble = ctk.CTkFrame(row, fg_color="#8b0000", corner_radius=18)
                bubble.pack(side="right")
                tk.Label(bubble, text=raw_message, bg="#8b0000", fg="white", font=("Helvetica", 11), justify="left", wraplength=450).pack(padx=16, pady=10)
            else:
                avatar_frame = tk.Frame(row, bg="#ffffff")
                avatar_frame.pack(side="left", fill="y")
                
                msg_avatar_bg = ctk.CTkFrame(avatar_frame, width=28, height=28, corner_radius=14, fg_color=self.get_blood_color(self.current_partner_bt))
                msg_avatar_bg.pack_propagate(False)
                msg_avatar_bg.pack(side="bottom", padx=(0, 8), pady=(0, 2)) 
                ctk.CTkLabel(msg_avatar_bg, text=self.current_partner_bt, text_color="white", font=("Helvetica", 8, "bold")).place(relx=0.5, rely=0.5, anchor="center")

                bubble = ctk.CTkFrame(row, fg_color="#f4f4f5", corner_radius=18)
                bubble.pack(side="left")
                tk.Label(bubble, text=raw_message, bg="#f4f4f5", fg="#111827", font=("Helvetica", 11), justify="left", wraplength=450).pack(padx=16, pady=10)
                
        if messages and messages[-1]['sender_id'] == me:
            last_msg_is_read = messages[-1]['is_read']
            status_text = "Seen" if last_msg_is_read == 1 else "Sent"
            
            seen_row = tk.Frame(self.chat_inner_frame, bg="#ffffff")
            seen_row.pack(fill="x", pady=(2, 10), padx=35)
            tk.Label(seen_row, text=status_text, font=("Helvetica", 9, "italic"), fg="#9ca3af", bg="#ffffff").pack(side="right")

        self.chat_canvas.update_idletasks()
        self.chat_canvas.configure(scrollregion=self.chat_canvas.bbox("all"))
        
        # FIX: Re-apply smooth scroll to newly loaded message bubbles
        self.apply_smooth_scroll(self.chat_canvas, self.chat_inner_frame)
        
        if not auto:
            self.chat_canvas.yview_moveto(1.0)

    def send_message(self):
        msg_text = self.msg_entry.get().strip()
        if not msg_text or msg_text == "Type a message..." or not self.current_chat_partner_id: return

        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO messages (sender_id, receiver_id, message, is_read) 
                VALUES (%s, %s, %s, 0)
            """, (self.controller.current_user_id, self.current_chat_partner_id, msg_text))
            conn.commit()
        except Exception as e:
            print(f"Database Error: {e}")
            return
        finally:
            if 'conn' in locals() and conn.is_connected():
                cursor.close()
                conn.close()

        self.msg_entry.delete(0, tk.END)
        self.msg_entry.insert(0, "Type a message...")
        self.msg_entry.config(fg="#999999")
        self.active_chat_frame.focus_set()
        
        self.load_chat_history(auto=False)
        self.load_requests(auto=False)

flask_app = Flask(__name__)

VERIFICATION_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bloodifind - Verification</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f4f9; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
        .card { background-color: #ffffff; padding: 40px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); text-align: center; max-width: 400px; width: 90%; border-top: 5px solid #8B0000; }
        .icon { font-size: 50px; margin-bottom: 15px; }
        .success-icon { color: #16a34a; }
        .info-icon { color: #0284c7; }
        .error-icon { color: #ef4444; }
        h1 { color: #111827; font-size: 24px; margin-bottom: 10px; margin-top: 0; }
        p { color: #6b7280; font-size: 16px; line-height: 1.5; margin-bottom: 25px; }
        .action-text { font-weight: bold; color: #374151; }
    </style>
</head>
<body>
    <div class="card">
        {% if status == 'success' %}
            <div class="icon success-icon">✔</div>
        {% elif status == 'info' %}
            <div class="icon info-icon">ℹ</div>
        {% else %}
            <div class="icon error-icon">✖</div>
        {% endif %}
        <h1>{{ title }}</h1>
        <p>{{ message }}</p>
        {% if status != 'error' %}
        <p class="action-text">You may now close this window and return to the Bloodifind Desktop App to log in.</p>
        {% endif %}
    </div>
</body>
</html>
"""

@flask_app.route('/verify', methods=['GET'])
def verify_email():
    token = request.args.get('token')
    
    if not token:
        return render_template_string(VERIFICATION_HTML, status='error', title='Verification Failed', message='No verification token provided in the link.')
        
    try:
        # Decode the token, enforcing a 1-hour (3600 seconds) expiration limit
        email = serializer.loads(token, salt=SECURITY_PASSWORD_SALT, max_age=3600)
        
    except SignatureExpired:
        return render_template_string(VERIFICATION_HTML, status='error', title='Link Expired', message='The verification link has expired. Please request a new one.')
    except BadSignature:
        return render_template_string(VERIFICATION_HTML, status='error', title='Invalid Link', message='The verification link is invalid or corrupted.')


    from db_helper import get_db_connection
    conn = get_db_connection()
    if not conn:
        return render_template_string(VERIFICATION_HTML, status='error', title='Connection Error', message='Could not connect to the database.')
        
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT is_verified FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        
        if not user:
            return render_template_string(VERIFICATION_HTML, status='error', title='User Not Found', message='We could not find an account associated with this email.')
            
        if user[0] == 1:
            return render_template_string(VERIFICATION_HTML, status='info', title='Already Verified!', message='Your account has already been verified.')
            
        cursor.execute("UPDATE users SET is_verified = 1 WHERE email = %s", (email,))
        conn.commit()
        
        return render_template_string(VERIFICATION_HTML, status='success', title='Email Verified Successfully!', message='Thank you for verifying your email address. Your account is now active.')
        
    except Exception as e:
        return render_template_string(VERIFICATION_HTML, status='error', title='System Error', message=f'An unexpected error occurred: {e}')
    finally:
        cursor.close()
        conn.close()

def cleanup_unverified_users():
    """Runs continuously in the background, cleaning up expired unverified accounts."""
    while True:
        try:
            from db_helper import get_db_connection
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("""
                    DELETE FROM users 
                    WHERE is_verified = 0 
                    AND created_at < NOW() - INTERVAL 1 HOUR
                """)
                conn.commit()
                cursor.close()
                conn.close()
        except Exception as e:
            print(f"Cleanup thread error: {e}")
        
        time.sleep(5)

@flask_app.route('/report_unrecognized', methods=['GET'])
def report_unrecognized():
    token = request.args.get('token')
    
    if not token:
        return render_template_string(VERIFICATION_HTML, status='error', title='Report Failed', message='No authorization token provided.')

    try:
        # Token expires in 24 hours (86400 seconds) to prevent stale reports
        user_id = serializer.loads(token, salt='login-alert-salt', max_age=86400)
    except SignatureExpired:
        return render_template_string(VERIFICATION_HTML, status='error', title='Link Expired', message='This report link has expired.')
    except BadSignature:
        return render_template_string(VERIFICATION_HTML, status='error', title='Invalid Link', message='The report link is invalid or corrupted.')

    from db_helper import get_db_connection
    conn = get_db_connection()
    if not conn:
        return render_template_string(VERIFICATION_HTML, status='error', title='Connection Error', message='Could not connect to the database.')
        
    try:
        cursor = conn.cursor()
        
        # Prevent spamming the report button (check if a report was already submitted recently for the exact same reason)
        cursor.execute("""
            SELECT id FROM user_reports 
            WHERE reporter_id = %s AND reason = 'Other' AND description = 'Hacking/Unrecognized Device' 
            AND created_at > NOW() - INTERVAL 1 HOUR
        """, (user_id,))
        if cursor.fetchone():
            return render_template_string(VERIFICATION_HTML, status='info', title='Already Reported', message='You have already reported an unrecognized login recently. Admins are reviewing it.')

        # Insert the report
        query = """
            INSERT INTO user_reports (reporter_id, reported_user_id, reason, description, status, created_at)
            VALUES (%s, %s, 'Other', 'Hacking/Unrecognized Device', 'pending', NOW())
        """
        cursor.execute(query, (user_id, user_id))
        conn.commit()
        
        return render_template_string(VERIFICATION_HTML, status='success', title='Report Submitted', message='Thank you. We have received your report and administrators will investigate this unrecognized device.')
        
    except Exception as e:
        return render_template_string(VERIFICATION_HTML, status='error', title='System Error', message=f'An unexpected error occurred: {e}')
    finally:
        cursor.close()
        conn.close()

def start_flask_server():
    flask_app.run(port=5000, use_reloader=False)

if __name__ == "__main__":
    print("Starting background verification server on port 5000...")
    server_thread = threading.Thread(target=start_flask_server, daemon=True)
    server_thread.start()

    # 3. START THE CLEANUP THREAD right here, before the Splash Screen starts
    print("Starting background database cleanup thread...")
    cleanup_thread = threading.Thread(target=cleanup_unverified_users, daemon=True)
    cleanup_thread.start()
    # ---------------------------------------------------------

    # Keep your original app startup code below it completely untouched:
    splash_root = tk.Tk()
    splash = SplashScreen(splash_root)
    splash_root.mainloop()

    app = BloodifindApp()
    app.mainloop()