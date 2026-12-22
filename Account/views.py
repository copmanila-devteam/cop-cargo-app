from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import render, redirect, reverse

from django.contrib.auth.views import LoginView

from django.views.generic import TemplateView

from .forms import LoginForm, RegistrationForm

from django.contrib.auth.decorators import login_required

from django.contrib.auth import logout

from django.urls import reverse_lazy

from django.contrib import messages
from django.http import JsonResponse
import json
from .auth import Usertype
from .account_emails import send_welcome_email


class RegistrationView(TemplateView):


    template_name = 'Registration/register.html'


    def get(self,request, *args, **kwargs):

        form = RegistrationForm()


        return render(request, self.template_name, {'form': form})


    def post(self, request, *args, **kwargs):

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":

            data = json.loads(request.body)

            data_list = {

                'go_group_id': data.get('go_group_id'),

                'email': data.get('email'),

                'first_name':data.get('first_name'),

                'last_name':data.get('last_name'),

                'campus': data.get('campus'),

                'password1': data.get('password1'),

                'password2': data.get('password2'),

            }

            form = RegistrationForm(data_list)


            if form.is_valid():

                try:

                    user = form.save(commit=False)

                    user.type = 'LE'

                    user.save()

                    send_welcome_email(user, request.build_absolute_uri('/'))

                    return JsonResponse({'status':'success','message':'Registration Successful. You are now Registered', 'success_url':'/login/'})

                except Exception as error:

                    return JsonResponse({'status':'error','message':str(error)})

            else:

                return JsonResponse({'status':'error forms', 'messages':form.errors.get_json_data()})

        else:

            form = RegistrationForm()

            return render(request, self.template_name,{'form':form})


class LoginCargoView(LoginView):

    form_class = LoginForm

    template_name = 'Authentication/login.html'


    def dispatch(self, request, *args, **kwargs):

        user = self.request.user


        if user.is_authenticated:

            if not user.is_active:

                return redirect('login-cargo')

            return redirect(self.safe_next_url() or ('/reports/' if user.is_superuser else Usertype[user.type]))


        return super().dispatch(request, *args, **kwargs)

    def safe_next_url(self):
        """The ?next= page from an email button, only when it is a CarGO reports page on this site."""
        next_url = self.request.POST.get('next') or self.request.GET.get('next') or ''
        is_same_site = url_has_allowed_host_and_scheme(next_url, allowed_hosts={self.request.get_host()}, require_https=self.request.is_secure())
        return next_url if is_same_site and next_url.startswith('/reports/') else ''


    def post(self, request, *args, **kwargs):


        form = self.get_form()

        if form.is_valid():


            return self.form_valid(form)


        else:

           return render(request, self.template_name, {'form': form})


    def get_success_url(self):

        user = self.request.user

        return self.safe_next_url() or ('/reports/' if user.is_superuser else Usertype[user.type])

