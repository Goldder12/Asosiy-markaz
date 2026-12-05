/* Asosiy markaz — umumiy skript (Bootstrap 4 + jQuery) */
$(function () {
  // Tasdiqlash modali (o'chirish/arxivlash): tugmadagi data-action (POST manzil), data-title,
  // data-text, data-confirm (tugma matni) va data-btn (tugma sinfi) qo'yiladi.
  var defaults = {
    title: $('#confirmDeleteTitle').text(),
    text: $('#confirmDeleteText').text(),
    confirm: $('#confirmDeleteSubmit').text(),
    btn: 'btn-danger'
  };
  $('#confirmDeleteModal').on('show.bs.modal', function (event) {
    var trigger = $(event.relatedTarget);
    $('#confirmDeleteForm').attr('action', trigger.data('action') || '');
    $('#confirmDeleteTitle').text(trigger.data('title') || defaults.title);
    $('#confirmDeleteText').text(trigger.data('text') || defaults.text);
    $('#confirmDeleteSubmit')
      .text(trigger.data('confirm') || defaults.confirm)
      .removeClass('btn-danger btn-warning btn-primary')
      .addClass(trigger.data('btn') || defaults.btn);
  });

  // To'lovni bekor qilish modali (billing/tolov_royxati.html): tugmadagi data-action (POST manzil)
  // va data-text modal ichiga qo'yiladi, sabab maydoni tozalanadi.
  $('#bekorModal').on('show.bs.modal', function (event) {
    var trigger = $(event.relatedTarget);
    $('#bekorForm').attr('action', trigger.data('action') || '');
    $('#bekorModalText').text(trigger.data('text') || '');
    $('#bekorSabab').val('');
  });

  // Inline onclick o'rniga: <button data-ui="print|back"> (data-action — POST manzil uchun band)
  $(document).on('click', '[data-ui="print"]', function () {
    window.print();
  });
  $(document).on('click', '[data-ui="back"]', function () {
    window.history.back();
  });
});
