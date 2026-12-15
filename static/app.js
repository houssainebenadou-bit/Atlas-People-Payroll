// Amelioration progressive : CIN toujours en majuscules.
document.querySelectorAll('input[name="cin"]').forEach(function (champ) {
  champ.addEventListener('input', function () { champ.value = champ.value.toUpperCase(); });
});

function basculerSombre(){document.body.classList.toggle('sombre');
 localStorage.setItem('atlas_sombre',document.body.classList.contains('sombre')?'1':'0');}
if(localStorage.getItem('atlas_sombre')==='1')document.body.classList.add('sombre');
