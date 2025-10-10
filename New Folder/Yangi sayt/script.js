// Smooth scrolling
function scrollToSection(sectionId) {
    document.getElementById(sectionId).scrollIntoView({
        behavior: 'smooth'
    });
}

// Certificate functions
function openCertificate(imageSrc) {
    const modal = document.getElementById('certificateModal');
    const modalImage = document.getElementById('modalImage');
    
    modalImage.src = imageSrc;
    modal.style.display = 'block';
    
    // Prevent body scroll when modal is open
    document.body.style.overflow = 'hidden';
}

function closeCertificate() {
    const modal = document.getElementById('certificateModal');
    modal.style.display = 'none';
    document.body.style.overflow = 'auto';
}

function downloadCertificate(pdfPath) {
    // Create temporary link for download
    const link = document.createElement('a');
    link.href = pdfPath;
    link.download = pdfPath.split('/').pop();
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

// Close modal when clicking outside
document.getElementById('certificateModal').addEventListener('click', function(e) {
    if (e.target === this) {
        closeCertificate();
    }
});

// Close modal with Escape key
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        closeCertificate();
    }
});

// Form submission to Telegram
document.getElementById('contact-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const formData = {
        name: document.getElementById('name').value,
        phone: document.getElementById('phone').value,
        message: document.getElementById('message').value,
        location: document.getElementById('location-text').textContent
    };
    
    // Telegram botga ma'lumot yuborish
    sendToTelegram(formData);
});

function sendToTelegram(data) {
    const botToken = 'YOUR_BOT_TOKEN'; // O'z bot tokenizingizni qo'ying
    const chatId = 'YOUR_CHAT_ID'; // O'z chat ID'ingizni qo'ying
    
    const text = `📩 Yangi Xabar!\n\n👤 Ism: ${data.name}\n📞 Telefon: ${data.phone}\n📍 Manzil: ${data.location}\n💬 Xabar: ${data.message}`;
    
    // Telegram API orqali yuborish
    fetch(`https://api.telegram.org/bot${botToken}/sendMessage`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            chat_id: chatId,
            text: text,
            parse_mode: 'HTML'
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.ok) {
            alert('Xabaringiz yuborildi! Tez orada aloqaga chiqamiz.');
            document.getElementById('contact-form').reset();
        } else {
            alert('Xatolik yuz berdi. Iltimos, qaytadan urinib ko\'ring.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Xatolik yuz berdi. Iltimos, qaytadan urinib ko\'ring.');
    });
}