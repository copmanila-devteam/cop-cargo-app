import codecs

# Read the current attendees.js (with CRLF line endings)
with codecs.open('cashier/static/js/attendees.js', 'r', encoding='utf-8', newline='') as f:
    content = f.read()

# Find and update loadInviteLink
# Pattern: after setting the URL, add the expiration display code
old_text = "if (data['Status'] == 'Success'){\r\n\r\n                this.inviteLinkTarget.value = data['url'];\r\n\r\n            }"

new_text = """if (data['Status'] == 'Success'){

                this.inviteLinkTarget.value = data['url'];

                // Display expiration period
                const expiresAt = data['expires_at'];
                if (this.hasExpiresAtTarget) {

                    if (expiresAt) {

                        this.expiresAtTarget.textContent = expiresAt;

                        this.inviteExpiryTarget.classList.remove('d-none');

                    } else {

                        this.expiresAtTarget.textContent = 'Never';

                    }

                }

            }"""

content = content.replace(old_text, new_text)

# Also update regenerateInviteLink
old_regen = "if (data['Status'] == 'Success'){\\r\\n\\r\\n                this.inviteLinkTarget.value = data['url'];\\r\\n\\r\\n                this._flashInviteMessage('New link ready');"

new_regen = """if (data['Status'] == 'Success'){

                this.inviteLinkTarget.value = data['url'];

                // Update expiration display
                const expiresAt = data['expires_at'];
                if (this.hasExpiresAtTarget) {

                    if (expiresAt) {

                        this.expiresAtTarget.textContent = expiresAt;

                        this.inviteExpiryTarget.classList.remove('d-none');

                    } else {

                        this.expiresAtTarget.textContent = 'Never';

                    }

                }

                this._flashInviteMessage('New link ready');"""

content = content.replace(old_regen, new_regen)

# Write the updated content (preserving CRLF)
with codecs.open('cashier/static/js/attendees.js', 'w', encoding='utf-8', newline='') as f:
    f.write(content)
print("Updated attendees.js")
