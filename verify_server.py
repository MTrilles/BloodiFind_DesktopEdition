from flask import Flask, request, render_template
from db_helper import get_db_connection

app = Flask(__name__)

@app.route('/verify', methods=['GET'])
def verify_email():
    email = request.args.get('email')
    
    if not email:
        return render_template('verification_result.html', 
                               status='error', 
                               title='Verification Failed', 
                               message='No email address was provided in the link.')
        
    conn = get_db_connection()
    if not conn:
        return render_template('verification_result.html', 
                               status='error', 
                               title='Connection Error', 
                               message='Could not connect to the database. Please try again later.')
        
    try:
        cursor = conn.cursor()
        
        # 1. Check if user exists
        cursor.execute("SELECT is_verified FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        
        if not user:
            return render_template('verification_result.html', 
                                   status='error', 
                                   title='User Not Found', 
                                   message='We could not find an account associated with this email.')
            
        # 2. Check if they are already verified
        if user[0] == 1:
            return render_template('verification_result.html', 
                                   status='info', 
                                   title='Already Verified!', 
                                   message='Your account has already been verified.')
            
        # 3. Update the database: Change is_verified from 0 to 1
        cursor.execute("UPDATE users SET is_verified = 1 WHERE email = %s", (email,))
        conn.commit()
        
        # 4. Show the Success Webpage
        return render_template('verification_result.html', 
                               status='success', 
                               title='Email Verified Successfully!', 
                               message='Thank you for verifying your email address. Your account is now active.')
        
    except Exception as e:
        return render_template('verification_result.html', 
                               status='error', 
                               title='System Error', 
                               message=f'An unexpected error occurred: {e}')
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    print("Verification server running on http://127.0.0.1:5000")
    app.run(port=5000, debug=True)