# Current deployment

The frontend is live at https://chandigarhdalaundas-slambook.vercel.app and uses the HTTPS backend at https://rachit.eastasia.cloudapp.azure.com. The backend runs as `slambook-api` on the Azure Ubuntu VM, behind Nginx. It uses one worker and stores responses in `/home/rachit/slambook-data/responses.sqlite3`; the directory and database are private to the VM user. Original images, signature, answers, and saved HTML are stored in the database.

The VM uses a Let's Encrypt certificate and certbot's renewal timer; its deploy hook reloads Nginx. SMTP settings are in the private `/home/rachit/slambook-deploy/app/.env` file and must never be committed or copied into frontend variables. Vercel production variables contain only public frontend configuration.

To list responses from the Windows laptop:

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_slambook_azure" rachit@104.208.117.62 "/home/rachit/slambook-deploy/venv/bin/python /home/rachit/slambook-deploy/app/manage.py list"
```

To export a response on the VM, use the ID from that list and choose a new private directory:

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_slambook_azure" rachit@104.208.117.62 "/home/rachit/slambook-deploy/venv/bin/python /home/rachit/slambook-deploy/app/manage.py export RESPONSE_ID /home/rachit/slambook-data/export-RESPONSE_ID"
```

The SQLite database is currently a single copy on the VM disk. Configure and test an independent backup before relying on it; copying an actively written database as an ordinary file can produce an inconsistent backup, so use SQLite's online backup API or a coordinated disk snapshot. VM operation and storage can consume student credits. There is no CAPTCHA per the owner's choice; monitor for abuse and email quotas. No application photo-size cap is configured, although the VM's memory, disk, and network impose practical limits.

The single worker and explicit `ALLOW_VM_SQLITE=true` are important: the latter is only for a VM and must never be enabled on App Service's network filesystem. The owner can inspect backend status using `sudo systemctl status slambook-api` on the VM. A production test with 5.9 MB images was accepted; Gmail accepted both test messages. Acceptance does not prove inbox delivery.

The backend allows the requested Vercel hostname and the project?s alternate production alias. Both must stay in `ALLOWED_ORIGINS`; browsers otherwise can submit successfully but block the success response.

The HTML redirects Vercel-hosted aliases and generated deployment URLs to the stable production hostname before the app loads. Consequently, opening a Vercel preview URL also takes you to production once deployment protection permits access; do not rely on it to preview changes. Drafts in browser storage are scoped to their original hostname. The backend still allows the original alternate production hostname for already-open pages.
