# Hosting Peradox on Oracle Cloud (OCI) Always Free Tier

## 1. Create the Always Free Ubuntu VM
1. Sign in to Oracle Cloud Console → **Compute → Instances → Create Instance**.
2. Name: `peradox-bot`.
3. **Image and Shape**:
   - Image: **Ubuntu 24.04 Minimal** or **Ubuntu 22.04**.
   - Shape: **Always Free-eligible** (`VM.Standard.E2.1.Micro` AMD or `VM.Standard.A1.Flex` ARM with 1 OCPU / 6 GB RAM).
4. **Add SSH Keys**: Download and save your private key (`ssh-key-*.key`).
5. Click **Create** and note your instance's **Public IPv4 Address**.

*(Note: Peradox uses outbound Telegram long-polling only, so you do **not** need to open any extra inbound ports beyond SSH port 22.)*

---

## 2. Upload Peradox From Windows PowerShell
First stop any local `main.py` running on your PC (`Ctrl+C`) so two instances don't poll with the same `BOT_TOKEN`.

From Windows PowerShell in `d:\Peradox` (replace `<KEY_PATH>` and `<PUBLIC_IP>`):

```powershell
# Prepare /opt/peradox on the server
ssh -i "<KEY_PATH>" ubuntu@<PUBLIC_IP> "sudo mkdir -p /opt/peradox && sudo chown ubuntu:ubuntu /opt/peradox"

# Upload project files (excluding local Windows .venv and __pycache__)
scp -i "<KEY_PATH>" -r main.py requirements.txt .env .env.example peradox deploy ubuntu@<PUBLIC_IP>:/opt/peradox/
```

---

## 3. Install Dependencies & Enable 24/7 Auto-Start (`systemd`)
SSH into your Oracle Cloud VM and run the setup script:

```bash
ssh -i "<KEY_PATH>" ubuntu@<PUBLIC_IP>
cd /opt/peradox
chmod +x deploy/setup_ubuntu.sh
./deploy/setup_ubuntu.sh
```

---

## 4. Manage & Monitor the Bot
- **Check status:** `sudo systemctl status peradox`
- **Live logs:** `sudo journalctl -u peradox -f`
- **Restart after editing `.env`:** `sudo systemctl restart peradox`
- **Stop bot:** `sudo systemctl stop peradox`
- **Backup SQLite database:** `/opt/peradox/data/peradox.db`
