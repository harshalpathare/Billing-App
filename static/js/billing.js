let cart = [];
window.inventoryData = [];

// Load inventory and set date on startup
window.onload = () => {
    loadInventory();
    const dateInput = document.getElementById('bill-date');
    if (dateInput) {
        dateInput.value = new Date().toISOString().split('T')[0];
    }
};

// --- 1. INVENTORY MANAGEMENT ---

async function loadInventory() {
    try {
        const res = await fetch('/api/products');
        const products = await res.json();
        window.inventoryData = products; // Store for autofill
        
        // Populate the Drop-down Suggestions (Datalist)
        const dataList = document.getElementById('inventory-list');
        if (dataList) {
            dataList.innerHTML = products.map(p => `<option value="${p.name}">`).join('');
        }

        // Populate Sidebar List
        renderSidebar(products);
    } catch (err) {
        console.error("Failed to load inventory:", err);
    }
}

function renderSidebar(products) {
    const sidebarList = document.getElementById('inventory-items-list');
    if (!sidebarList) return;
    sidebarList.innerHTML = products.map(p => `
        <div class="p-3 bg-gray-50 rounded-xl flex justify-between items-center border border-gray-100">
            <div class="flex-1">
                <p class="font-bold text-sm uppercase">${p.name}</p>
                <p class="text-[10px] text-gray-500">Rate: ₹${p.price} | GST: ${p.gst}%</p>
            </div>
            <div class="flex gap-2">
                <button onclick='prepareEdit(${JSON.stringify(p)})' class="text-blue-500 text-xs font-bold">Edit</button>
                <button onclick="deleteProduct(${p.id})" class="text-red-400 text-xs hover:font-bold">Delete</button>
            </div>
        </div>
    `).join('');
}

// Sidebar Search Filter
function filterInventory() {
    const searchTerm = document.getElementById('inventory-search').value.toLowerCase();
    const listItems = document.getElementById('inventory-items-list').children;
    for (let item of listItems) {
        const name = item.querySelector('p').innerText.toLowerCase();
        item.style.display = name.includes(searchTerm) ? "" : "none";
    }
}

async function saveToDB() {
    const name = document.getElementById('db-name').value.trim();
    if(!name) return alert("Please enter an item name");

    const data = {
        name: name,
        hsn: document.getElementById('db-hsn').value || "---",
        price: parseFloat(document.getElementById('db-price').value) || 0,
        gst: parseFloat(document.getElementById('db-gst').value) || 0
    };

    const res = await fetch('/api/save_product', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
    });

    if(res.ok) {
        ['db-name', 'db-hsn', 'db-price', 'db-gst'].forEach(id => document.getElementById(id).value = '');
        loadInventory();
    }
}

function prepareEdit(product) {
    document.getElementById('db-name').value = product.name;
    document.getElementById('db-hsn').value = product.hsn;
    document.getElementById('db-price').value = product.price;
    document.getElementById('db-gst').value = product.gst;
    
    const saveBtn = document.querySelector('button[onclick="saveToDB()"]');
    saveBtn.innerText = "UPDATE PRODUCT";
    saveBtn.onclick = () => finalizeEdit(product.id);
    saveBtn.classList.replace('bg-blue-600', 'bg-orange-500');
}

async function finalizeEdit(id) {
    const data = {
        name: document.getElementById('db-name').value,
        hsn: document.getElementById('db-hsn').value,
        price: document.getElementById('db-price').value,
        gst: document.getElementById('db-gst').value
    };

    const res = await fetch(`/api/edit_product/${id}`, {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
    });

    if(res.ok) { location.reload(); }
}

async function deleteProduct(id) {
    if(confirm("Delete this product from inventory?")) {
        await fetch(`/api/delete_product/${id}`, { method: 'DELETE' });
        loadInventory();
    }
}

// --- 2. BILLING LOGIC ---

function autoFill(val) {
    const item = window.inventoryData.find(p => p.name.toUpperCase() === val.toUpperCase());
    if(item) {
        document.getElementById('bill-price').value = item.price;
        document.getElementById('bill-gst').value = item.gst;
        window.currentHSN = item.hsn;
    }
}

function addToBill() {
    const nameInput = document.getElementById('bill-name');
    const name = nameInput.value.trim();
    const qtyVal = document.getElementById('bill-qty').value || 1;
    const unit = document.getElementById('bill-unit').value; 
    const price = parseFloat(document.getElementById('bill-price').value) || 0;
    const gst = parseFloat(document.getElementById('bill-gst').value) || 0;

    if(!name) return alert("Please select or type an item");

    const numericQty = parseFloat(qtyVal);
    const taxableValue = numericQty * price;
    const taxAmount = taxableValue * (gst / 100);
    const total = taxableValue + taxAmount;

    cart.push({
        id: Date.now(),
        name: name.toUpperCase(),
        qty: `${qtyVal} ${unit}`, 
        price: price,
        gstRate: gst,
        hsn: window.currentHSN || "---",
        total: total.toFixed(2)
    });

    renderCart();
    nameInput.value = '';
    document.getElementById('bill-qty').value = '1';
    document.getElementById('bill-price').value = '';
    document.getElementById('bill-gst').value = '';
    window.currentHSN = "---";
}

function renderCart() {
    const display = document.getElementById('cart-display');
    if (cart.length === 0) {
        display.innerHTML = `<p class="text-center text-gray-400 text-sm italic">No items added to bill yet.</p>`;
        updateTotal();
        return;
    }

    display.innerHTML = cart.map((item, index) => `
        <div class="flex justify-between items-center p-4 bg-white border rounded-2xl shadow-sm border-gray-100 mb-2">
            <div class="flex-1">
                <p class="font-black text-gray-800 uppercase text-sm">${item.name}</p>
                <p class="text-[11px] text-gray-500 font-bold">${item.qty} × ₹${item.price} <span class="text-blue-400 ml-2">GST ${item.gstRate}%</span></p>
            </div>
            <div class="text-right flex items-center gap-2">
                <p class="font-black text-lg text-slate-900 mr-4">₹${item.total}</p>
                
                <button onclick="editCartItem(${index})" class="text-blue-500 p-2 hover:bg-blue-50 rounded-xl transition-all">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
                        <path d="M13.586 3.586a2 2 0 112.828 2.828l-.793.793-2.828-2.828.793-.793zM11.379 5.793L3 14.172V17h2.828l8.38-8.379-2.83-2.828z" />
                    </svg>
                </button>

                <button onclick="removeFromCart(${item.id})" class="text-red-400 p-2 hover:bg-red-50 rounded-xl transition-all">
                    <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
                    </svg>
                </button>
            </div>
        </div>
    `).join('');
    updateTotal();
}
function editCartItem(index) {
    const item = cart[index];

    // 1. Put the values back into the input fields
    document.getElementById('bill-name').value = item.name;
    
    // Separate number from unit (e.g., "10 KG" -> 10)
    const qtyPart = item.qty.split(' ')[0];
    const unitPart = item.qty.split(' ')[1];
    
    document.getElementById('bill-qty').value = qtyPart;
    document.getElementById('bill-unit').value = unitPart;
    document.getElementById('bill-price').value = item.price;
    document.getElementById('bill-gst').value = item.gstRate;
    
    // 2. Remove the item from the cart array
    cart.splice(index, 1);

    // 3. Refresh the display
    renderCart();

    // 4. Scroll to top so user sees the editor
    window.scrollTo({ top: 0, behavior: 'smooth' });
    
    // 5. Focus on the quantity field for quick editing
    document.getElementById('bill-qty').focus();
}
function updateTotal() {
    const subtotal = cart.reduce((sum, item) => sum + parseFloat(item.total), 0);
    const transport = parseFloat(document.getElementById('transport-cost').value) || 0;
    const other = parseFloat(document.getElementById('other-cost').value) || 0;
    const grandTotal = (subtotal + transport + other).toFixed(2);
    document.getElementById('live-total').innerText = grandTotal;
}

function removeFromCart(id) {
    cart = cart.filter(item => item.id !== id);
    renderCart();
}
function resetBill() {
    // 1. Ask for confirmation so the user doesn't lose work by accident
    if (confirm("Are you sure you want to clear this bill? All added items and client details will be removed.")) {
        
        // 2. Empty the cart array
        cart = [];
        
        // 3. Clear the Client/Invoice inputs
        const inputsToClear = ['cust-name', 'cust-gst', 'bill-no', 'transport-cost', 'other-cost', 'bill-name', 'bill-price', 'bill-gst'];
        inputsToClear.forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                // Reset costs to '0', others to empty string
                element.value = id.includes('cost') ? '0' : '';
            }
        });

        // 4. Reset the date to today
        const dateInput = document.getElementById('bill-date');
        if (dateInput) {
            dateInput.value = new Date().toISOString().split('T')[0];
        }

        // 5. Update the UI (the list of items and total)
        renderCart();
        
        console.log("Bill cleared successfully.");
    }
}
// --- 3. PREVIEW & PRINT LOGIC ---

function openPreview() {
    if (cart.length === 0) return alert("Add items to the cart first!");
    
    const modal = document.getElementById('preview-modal');
    const content = document.getElementById('preview-content');

    const transport = document.getElementById('transport-cost').value || 0;
    const other = document.getElementById('other-cost').value || 0;
    const grandTotal = document.getElementById('live-total').innerText;

    let rows = cart.map((item, i) => `
        <tr class="border-b text-[10px]">
            <td class="py-2 pr-2">${i+1}</td>
            <td class="py-2"><strong>${item.name}</strong><br><span class="text-gray-400 text-[8px]">HSN: ${item.hsn}</span></td>
            <td class="py-2 text-center">${item.qty}</td>
            <td class="py-2 text-right">₹${item.price}</td>
            <td class="py-2 text-center">${item.gstRate}%</td>
            <td class="py-2 text-right">₹${item.total}</td>
        </tr>
    `).join('');

    content.innerHTML = `
        <div class="border-b pb-4 mb-4 text-center">
            <h2 class="text-lg font-black uppercase">Ratanlal Maniklal Bohara</h2>
            <p class="text-[9px] text-gray-500 uppercase tracking-widest">Tax Invoice Preview</p>
        </div>
        <div class="flex justify-between text-[10px] mb-6 bg-gray-50 p-3 rounded-xl">
            <div>
                <p class="text-gray-400">BILL TO:</p>
                <p class="uppercase font-bold text-sm">${document.getElementById('cust-name').value || 'CASH CUSTOMER'}</p>
                <p>GST: ${document.getElementById('cust-gst').value || '---'}</p>
            </div>
            <div class="text-right">
                <p><strong>INV NO:</strong> ${document.getElementById('bill-no').value || 'TEMP'}</p>
                <p><strong>DATE:</strong> ${document.getElementById('bill-date').value}</p>
            </div>
        </div>
        <table class="w-full text-left">
            <thead>
                <tr class="border-b-2 text-[10px] text-gray-400 uppercase">
                    <th class="py-2">Sr.</th><th>Item</th><th class="text-center">Qty</th>
                    <th class="text-right">Rate</th><th class="text-center">GST</th><th class="text-right">Amt</th>
                </tr>
            </thead>
            <tbody>${rows}</tbody>
        </table>
        <div class="mt-6 pt-4 border-t-2 border-dashed flex justify-end">
            <div class="w-1/2 space-y-1 text-right text-xs">
                <div class="flex justify-between text-gray-500"><span>Transport:</span><span>₹${transport}</span></div>
                <div class="flex justify-between text-gray-500"><span>Other:</span><span>₹${other}</span></div>
                <div class="flex justify-between font-black text-blue-600 text-lg border-t pt-2 mt-2">
                    <span>TOTAL:</span><span>₹${grandTotal}</span>
                </div>
            </div>
        </div>
    `;
    modal.classList.remove('hidden');
}

function closePreview() {
    document.getElementById('preview-modal').classList.add('hidden');
}

async function downloadPDF() {
    const billData = {
        customer_name: document.getElementById('cust-name').value || "Cash",
        customer_gst: document.getElementById('cust-gst').value || "---",
        bill_no: document.getElementById('bill-no').value || "---",
        bill_date: document.getElementById('bill-date').value,
        items: cart,
        transport_cost: parseFloat(document.getElementById('transport-cost').value) || 0,
        other_cost: parseFloat(document.getElementById('other-cost').value) || 0,
        total: document.getElementById('live-total').innerText
    };

    const response = await fetch('/api/generate_pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(billData)
    });

    if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `Bill_${billData.bill_no}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        closePreview();
    }
}